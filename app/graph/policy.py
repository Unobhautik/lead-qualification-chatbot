"""The flowchart, as plain Python.

`run_policy(state, analysis)` takes the saved state and what the visitor said
(already understood by the NLU) and returns the state updates and the bot's
scripted lines. It is deterministic: same input, same output, no LLM.

It works in two phases:
1. apply()   take what the visitor said and fill or correct slots, validating
             each value for the step we are on.
2. advance() walk the flowchart from the current lane, running every check in
             the flowchart's order, until it reaches a question that still needs
             an answer or an ending.

Because advance() re-walks from the slots, a visitor who gives several answers
at once ("I'm Raj, I want a new-build in SW3 3RB, budget 2m") skips the questions
they already answered, but every check still runs in order.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from app import messages as M
from app.config import NEW_BUILD_MIN_BUDGET
from app.data import get_dataset
from app.graph.state import PENDING_QUESTION_KEY, TurnAnalysis
from app.parsing import (
    format_gbp,
    is_partial_postcode,
    mask_email,
    mask_phone,
    normalise_postcode,
    parse_budget,
    parse_email,
    parse_phone,
    parse_yes_no,
)
from app.tools import (
    available_matches,
    check_new_build_budget,
    check_seller_coverage,
    find_property,
    listings_at_postcode,
)

# slots that belong to one buy/sell journey; cleared on change of mind or reassist
JOURNEY_SLOTS = {
    "lane": None, "journey": None, "intent": None, "wants_specific": None, "category": None,
    "budget": None, "budget_text": None, "postcode": None, "property_query": None,
    "property_attempts": 0, "candidates": [], "selected_property": None, "c_failed": False,
    "matches": [], "outcome": None, "contact_refusals": 0,
}

BUDGET_STEPS = {"A1", "B1", "C5"}
POSTCODE_STEPS = {"A3", "B2", "D1"}
MAX_RETRIES_BEFORE_HINT = 3


def initial_state() -> dict:
    return {
        "step": "HOME", "ended": False, "name": None, "name_declined": False,
        "phone": None, "email": None, "leads": [], "retries": {},
        **copy.deepcopy(JOURNEY_SLOTS),
    }


@dataclass
class PolicyResult:
    updates: dict
    lines: list[str] = field(default_factory=list)
    cards: list[dict] = field(default_factory=list)
    quick_replies: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)


class _Run:
    def __init__(self, state: dict, a: TurnAnalysis):
        base = initial_state()
        base.update({k: copy.deepcopy(v) for k, v in state.items() if k in base or k in JOURNEY_SLOTS})
        self.s = base
        self.a = a
        self.lines: list[str] = []
        self.cards: list[dict] = []
        self.quick: list[str] = []
        self.checks: list[dict] = []
        self.invalid: str | None = None
        self.progressed = False  # the visitor changed lane or category this turn
        self.step_at_start = self.s["step"]
        self.user_text = str(state.get("user_text") or "")

    # ---------- helpers ----------
    def say(self, text: str) -> None:
        self.lines.append(text)

    def check(self, rule: str, passed: bool, detail: str = "") -> bool:
        self.checks.append({"step": self.s["step"], "rule": rule, "passed": passed, "detail": detail})
        return passed

    def ask(self, step: str, text: str, quick: list[str] | None = None) -> None:
        self.s["step"] = step
        self.say(text)
        self.quick = quick or []

    def end(self, outcome: str, text: str) -> None:
        name = self.s.get("name")
        self.say(f"Thanks for your time, {name}. {text}" if name else text)
        self.s.update(step="ENDED", ended=True, outcome=outcome, lane=None)

    def reset_journey(self) -> None:
        self.s.update(copy.deepcopy(JOURNEY_SLOTS))

    def mark_invalid(self, key: str) -> None:
        if self.progressed or self.a.side_question:
            return  # they said something else useful (or asked a question): no "invalid" nag
        step = self.s["step"]
        n = self.s["retries"].get(step, 0) + 1
        self.s["retries"][step] = n
        text = M.INVALID[key]
        if n >= MAX_RETRIES_BEFORE_HINT:
            text += " " + M.TOO_MANY_TRIES
        self.invalid = text

    # ---------- phase 1: apply what the visitor said ----------
    def apply(self) -> None:
        s, a = self.s, self.a
        step = s["step"]

        if s["ended"]:
            # a new message after an ending reopens the chat, keeping the name
            self.reset_journey()
            s.update(ended=False, step="REASSIST")
            step = "REASSIST"
            self.say("Welcome back.")

        if a.wants_to_end and step not in ("E3",):
            self.end("left", M.GOODBYE)
            return

        # name: asked once. If the visitor skips it, we carry on without it.
        if a.name and not s["name"]:
            s["name"] = a.name.strip().split()[0].title()[:40]
            self.say(M.greet_name(s["name"]))
        elif step == "ASK_NAME" and not a.name:
            gave_other_info = any((a.intent, a.category, a.property_reference, a.budget_text, a.postcode_text))
            if a.declines_name or a.wants_to_end or gave_other_info or s["retries"].get("ASK_NAME", 0) >= 1:
                s["name_declined"] = True  # skipped, refused, or two misses: carry on without it
            else:
                self.mark_invalid("name")  # a kind re-ask (silent when they asked something instead)

        # change of mind between buying and selling (any time before the chat ends)
        if a.intent and s["intent"] and a.intent != s["intent"] and step != "E3":
            keep = {k: s[k] for k in ("name", "name_declined", "phone", "email", "leads", "retries")}
            self.reset_journey()
            s.update(keep)
            s["intent"] = a.intent
            self.progressed = True
            self.say("No problem, let's look at selling instead." if a.intent == "sell" else "No problem, let's look at buying instead.")
        elif a.intent and not s["intent"]:
            s["intent"] = a.intent

        if step == "E3":
            self._apply_e3()
            return
        if step in ("E1", "E2"):
            self._apply_contact()
            return

        if step == "BUY_SELL" and not s["intent"] and not a.category and not a.property_reference:
            self.mark_invalid("buy_sell")

        # a property named early implies buying and goes straight to lane C
        if a.property_reference and s["intent"] in (None, "buy") and s["lane"] in (None, "C") and not s["selected_property"]:
            if step != "C1_PICK":
                s["intent"] = "buy"
                s["property_query"] = a.property_reference.strip()
                s["wants_specific"] = True

        if step == "SPECIFIC":
            yn = a.yes_no or ({True: "yes", False: "no"}.get(a.wants_specific_property))
            if yn == "yes":
                s["wants_specific"] = True
            elif yn == "no":
                s["wants_specific"] = False
            elif not a.category and not a.property_reference:
                self.mark_invalid("yes_no")
        elif a.wants_specific_property is not None and s["wants_specific"] is None and s["intent"] == "buy":
            s["wants_specific"] = a.wants_specific_property

        # new-build or resale (also a change of mind between the two)
        if a.category and s["intent"] in (None, "buy") and s["lane"] in (None, "A", "B"):
            if s["category"] and s["category"] != a.category:
                kind = "new-build" if a.category == "new_build" else "resale"
                self.say(f"No problem, let's look at {kind} homes instead.")
                self.progressed = True
                s["lane"] = None
                s["matches"] = []
            s["intent"] = "buy"
            s["category"] = a.category
            if s["wants_specific"] is None:
                s["wants_specific"] = False
        elif step == "NB_RESALE" and not a.category:
            self.mark_invalid("category")

        if step == "C1_PICK":
            self._apply_pick()

        # budget: only meaningful for buyers before lane E
        if a.budget_conflict and s["intent"] in (None, "buy") and step not in ("E1", "E2"):
            self.invalid = M.INVALID["budget_conflict"]
        elif s["intent"] in (None, "buy") and (a.budget_text or step in BUDGET_STEPS):
            text = a.budget_text or ""
            res = parse_budget(text)
            if res.amount:
                s["budget"], s["budget_text"] = res.amount, text
                if res.note == "range_upper":
                    self.say(f"I'll use the top of that range, {format_gbp(res.amount)}.")
            elif step == "B1" and text.strip() and res.note != "ambiguous":
                s["budget_text"] = text.strip()  # lane B: budget is only recorded, "flexible" is a fine answer
            elif step in BUDGET_STEPS and not self.a.side_question:
                self.mark_invalid("budget_ambiguous" if res.note == "ambiguous" else "budget")

        # postcode: only taken where a postcode is being asked for, or a lane needs one
        expects_postcode = step in POSTCODE_STEPS or s["lane"] in ("A", "B", "D") or s["intent"] == "sell"
        if expects_postcode and (a.postcode_text or step in POSTCODE_STEPS):
            pc = normalise_postcode(a.postcode_text)
            if pc:
                s["postcode"] = pc
            elif step in POSTCODE_STEPS and not self.a.side_question:
                self.mark_invalid("postcode_partial" if is_partial_postcode(a.postcode_text) else "postcode")

        if step == "C1" and not s["property_query"] and not self.a.side_question:
            self.invalid = M.WHICH_PROPERTY  # nothing usable, ask again

    def _apply_pick(self) -> None:
        s, a = self.s, self.a
        choice = (a.choice or a.property_reference or "").strip()
        ds = get_dataset()
        cands = [ds.by_id(pid) for pid in s["candidates"]]
        picked = None
        if choice.isdigit() and 1 <= int(choice) <= len(cands):
            picked = cands[int(choice) - 1]
        elif choice:
            low = choice.lower()
            labels = [c for c in cands if low == f"{c.property_name}, {c.town}".lower()]  # a quick reply
            fuzzy = [m.listing for m in find_property(choice) if m.listing.property_id in s["candidates"]]
            if len(fuzzy) > 1:  # same name twice: the place they named decides
                fuzzy = [c for c in fuzzy if _mentions_place(low, c)] or fuzzy
            if len(labels) == 1:
                picked = labels[0]
            elif len(fuzzy) == 1:
                picked = fuzzy[0]
            else:  # match on the part that differs, e.g. "the one in Oxford"
                hits = [c for c in cands if _mentions_place(low, c) or low in f"{c.address} {c.town} {c.postcode}".lower()]
                picked = hits[0] if len(hits) == 1 else None
        if picked:
            s["selected_property"] = picked.property_id
            s["candidates"] = []
        elif not a.side_question:
            self.mark_invalid("pick")

    def _apply_contact(self) -> None:
        s, a = self.s, self.a
        step = s["step"]
        if a.refuses_contact or (a.yes_no == "no" and not a.phone_text and not a.email_text):
            s["contact_refusals"] += 1
            if s["contact_refusals"] >= 2:
                self.end("declined_contact", M.CONTACT_REFUSED_FINAL)
            else:
                self.say(M.CONTACT_REFUSED_ONCE)
            return
        if step == "E1":
            phone = parse_phone(a.phone_text)
            if phone:
                s["phone"] = phone
                email = parse_email(a.email_text)  # both in one message is fine
                if email:
                    s["email"] = email
            elif not a.side_question:
                self.mark_invalid("phone")
        elif step == "E2":
            email = parse_email(a.email_text)
            if email:
                s["email"] = email
            elif not a.side_question:
                self.mark_invalid("email")

    def _apply_e3(self) -> None:
        s, a = self.s, self.a
        yn = a.yes_no
        if a.wants_to_end:
            yn = "no"
        if yn is None and (a.intent or a.category or a.property_reference):
            yn = "yes"  # "yes, I also want to sell my flat" style answers
        if yn == "no":
            self.say(M.GOODBYE)
            s.update(step="ENDED", ended=True)
            return
        if yn == "yes":
            keep = {k: s[k] for k in ("name", "name_declined", "phone", "email", "leads", "retries")}
            new_intent = a.intent
            self.reset_journey()
            s.update(keep)
            s["step"] = "REASSIST"
            if new_intent:
                s["intent"] = new_intent
            if a.category:
                s.update(intent="buy", category=a.category, wants_specific=False)
            if a.property_reference:
                s.update(intent="buy", property_query=a.property_reference, wants_specific=True)
            # "yes, I also want to sell my flat, it's GU1 3AD": keep details given in the same message
            pc = normalise_postcode(a.postcode_text) if a.postcode_text else None
            if pc and s["intent"]:
                s["postcode"] = pc
            if a.budget_text and s["intent"] == "buy" and not a.budget_conflict:
                res = parse_budget(a.budget_text)
                if res.amount:
                    s["budget"], s["budget_text"] = res.amount, a.budget_text
            if not (new_intent or a.category or a.property_reference):
                self.ask("REASSIST", M.REASSIST, ["Buy", "Sell"])
            return
        if not a.side_question:
            self.mark_invalid("yes_no")

    # ---------- phase 2: walk the flowchart ----------
    def advance(self) -> None:
        s = self.s
        if s["ended"]:
            return
        if self.invalid:
            # stay on the same step and ask again
            self.say(self.invalid)
            self._requick()
            return
        if s["step"] == "REASSIST" and self.lines and self.lines[-1] == M.REASSIST:
            return
        if s["step"] == "E3":  # still waiting on "anything else?" (e.g. after a side question)
            return self.ask("E3", "Is there anything else I can help you with?", ["Yes", "No"])

        for _ in range(25):  # bounded walk; every branch returns or moves on
            if not s["name"] and not s["name_declined"]:
                return self.ask("ASK_NAME", M.ASK_NAME)
            if not s["intent"]:
                if s["step"] == "REASSIST":
                    return self.ask("REASSIST", M.REASSIST, ["Buy", "Sell"])
                return self.ask("BUY_SELL", M.BUY_OR_SELL, ["Buy", "Sell"])

            lane = s["lane"]
            if lane is None:
                if s["intent"] == "sell":
                    s["lane"] = "D"
                elif s["property_query"] or (s["wants_specific"] and not s["c_failed"]):
                    s["lane"] = "C"
                elif s["category"]:
                    s["lane"] = "A" if s["category"] == "new_build" else "B"
                elif s["wants_specific"] is None:
                    return self.ask("SPECIFIC", M.SPECIFIC_PROPERTY, ["Yes", "No"])
                else:
                    return self.ask("NB_RESALE", M.NEW_BUILD_OR_RESALE, ["New-build", "Resale"])
                continue

            if lane == "A":
                if self._lane_a() == "stop":
                    return
            elif lane == "B":
                if self._lane_b() == "stop":
                    return
            elif lane == "C":
                if self._lane_c() == "stop":
                    return
            elif lane == "D":
                if self._lane_d() == "stop":
                    return
            elif lane == "E":
                return self._lane_e()
        raise RuntimeError("flow did not settle")  # pragma: no cover

    # lane A: new-build buyer
    def _lane_a(self) -> str:
        s = self.s
        if s["budget"] is None:
            self.ask("A1", M.ASK_BUDGET)
            return "stop"
        if not self.check("A2 budget >= £1,000,000", check_new_build_budget(s["budget"]), format_gbp(s["budget"])):
            self.end("M1", M.M1)
            return "stop"
        if not s["postcode"]:
            self.ask("A3", M.ASK_POSTCODE_BUYER)
            return "stop"
        listed = listings_at_postcode(s["postcode"], "new_build")
        if not self.check("A4 new-builds listed at postcode", bool(listed), f"{s['postcode']}: {len(listed)} listed"):
            self.end("M2", M.M2)
            return "stop"
        found = available_matches(s["postcode"], "new_build", max_price=s["budget"])
        if not self.check("A5 available new-build within budget", bool(found), f"{len(found)} available <= {format_gbp(s['budget'])}"):
            self.end("M3", M.M3)
            return "stop"
        self._show_matches(found, "new_build", "A")
        return "go"

    # lane B: resale buyer (budget recorded, never a filter)
    def _lane_b(self) -> str:
        s = self.s
        if s["budget"] is None and not s.get("budget_text"):
            self.ask("B1", M.ASK_BUDGET)
            return "stop"
        if not s["postcode"]:
            self.ask("B2", M.ASK_POSTCODE_BUYER)
            return "stop"
        listed = listings_at_postcode(s["postcode"], "resale")
        if not self.check("B3 resale homes listed at postcode", bool(listed), f"{s['postcode']}: {len(listed)} listed"):
            self.end("M2", M.M2)
            return "stop"
        found = available_matches(s["postcode"], "resale")
        if not self.check("B4 any resale available now", bool(found), f"{len(found)} available"):
            self.end("M3", M.M3)
            return "stop"
        self._show_matches(found, "resale", "B")
        return "go"

    # lane C: buyer with a specific property
    def _lane_c(self) -> str:
        s = self.s
        ds = get_dataset()
        if not s["selected_property"]:
            if s["candidates"]:
                cards = [ds.by_id(pid).card() for pid in s["candidates"]]
                self.ask("C1_PICK", M.pick_one(cards), [c["name"] + ", " + c["town"] for c in cards])
                return "stop"
            if not s["property_query"]:
                self.ask("C1", M.WHICH_PROPERTY)
                return "stop"
            query = s["property_query"]
            found = find_property(query)
            self.check("C2 found in property list", bool(found), f"'{query}': {len(found)} match(es)")
            if not found:
                s["property_attempts"] += 1
                s["property_query"] = None
                if s["property_attempts"] >= 2:
                    self.say(M.PROPERTY_NOT_FOUND_FINAL)
                    s.update(lane=None, wants_specific=False, c_failed=True)
                    return "go"  # continues at "New-build or resale?"
                self.ask("C1", M.PROPERTY_NOT_FOUND_RETRY)
                return "stop"
            if len(found) > 1:
                # "The Old Rectory in Richmond": the place they named settles which one
                said = f"{query} {self.user_text}".lower()
                by_place = [m for m in found if _mentions_place(said, m.listing)]
                if len(by_place) == 1:
                    found = by_place
                else:
                    s["candidates"] = [m.listing.property_id for m in found]
                    return "go"  # loop shows the pick list
            s["selected_property"] = found[0].listing.property_id

        p = ds.by_id(s["selected_property"])
        card = p.card()
        if self.check("C3 property available", p.is_available, f"{p.property_name}: {p.status}"):
            self.say(M.property_details(card))
            self.cards.append(card)
            s.update(lane="E", journey="C", matches=[card])
            return "go"

        # C5: sold or under offer. Say so once, ask the budget unless we already have it.
        if s["step"] != "C5":
            s["category"] = p.listing_category
            if s["budget"] is None:
                self.say(M.property_gone(card, budget_known=False))
                s["step"] = "C5"
                self.quick = []
                return "stop"
            self.say(M.property_gone(card, budget_known=True))
        if s["budget"] is None:
            self.ask("C5", M.ASK_BUDGET)
            return "stop"
        # C6: property type decides where to continue
        s["selected_property"] = None
        if p.listing_category == "new_build":
            if not self.check("C6 new-build budget >= £1,000,000", s["budget"] >= NEW_BUILD_MIN_BUDGET, format_gbp(s["budget"])):
                self.end("M1", M.M1)
                return "stop"
            s["lane"] = "A"  # continues at A3 (postcode); budget is not asked again
        else:
            s["lane"] = "B"  # continues at B2 (postcode)
        s["postcode"] = None
        return "go"

    # lane D: seller
    def _lane_d(self) -> str:
        s = self.s
        if not s["postcode"]:
            self.ask("D1", M.ASK_POSTCODE_SELLER)
            return "stop"
        covered = check_seller_coverage(s["postcode"])
        if not self.check("D2 postcode in seller coverage list", covered, s["postcode"]):
            self.end("M2", M.M2)
            return "stop"
        self.say(f"Good news, we cover {s['postcode']}, so we can help you sell.")
        s.update(lane="E", journey="D")
        return "go"

    # lane E: contact details and close (only reached by qualified visitors)
    def _lane_e(self) -> None:
        s = self.s
        if s["phone"] and s["email"] and s["step"] not in ("E1", "E2"):
            # reassist: details from earlier in the chat are reused, not asked again
            self.say(M.saved_contact(mask_phone(s["phone"]), mask_email(s["email"])))
        if not s["phone"]:
            return self.ask("E1", M.ASK_PHONE)
        if not s["email"]:
            return self.ask("E2", M.ASK_EMAIL)
        self._save_lead()
        prefix = f"Thanks, {s['name']}. " if s["name"] else ""
        self.ask("E3", prefix + M.CALL_BACK, ["Yes", "No"])
        s["outcome"] = "qualified"

    def _show_matches(self, found: list, category: str, journey: str) -> None:
        s = self.s
        cards = [p.card() for p in found]
        intro = M.matches_intro(len(cards), category)
        if s["name"]:
            intro = intro.replace("Good news,", f"Good news, {s['name']},", 1)
        self.say(intro + "\n" + "\n".join(M.listing_line(i, c) for i, c in enumerate(cards, 1)))
        self.cards.extend(cards)
        s.update(lane="E", journey=s["journey"] or journey, matches=cards)

    def _save_lead(self) -> None:
        s = self.s
        lead = {
            "journey": s["journey"] or "?",
            "name": s["name"],
            "intent": s["intent"],
            "category": s["category"],
            "budget": s["budget"],
            "postcode": s["postcode"],
            "property_id": (s["matches"][0]["property_id"] if s["journey"] == "C" and s["matches"] else None),
            "match_ids": [m["property_id"] for m in s["matches"]],
            "phone": s["phone"],
            "email": s["email"],
        }
        s["leads"] = [*s["leads"], lead]
        self.checks.append({"step": "E3", "rule": "lead captured", "passed": True, "detail": f"journey {lead['journey']}"})

    def _requick(self) -> None:
        step = self.s["step"]
        self.quick = {
            "BUY_SELL": ["Buy", "Sell"], "SPECIFIC": ["Yes", "No"], "NB_RESALE": ["New-build", "Resale"],
            "E3": ["Yes", "No"], "REASSIST": ["Buy", "Sell"],
        }.get(step, [])


def pending_question(state: dict) -> str | None:
    """The question the bot is waiting on, used to resume after a side question."""
    key = PENDING_QUESTION_KEY.get(state.get("step", ""))
    return getattr(M, key) if key else None


def _mentions_place(text: str, listing) -> bool:
    """True when the visitor's words name this listing's town or postcode district."""
    town = listing.town.lower()
    district = listing.postcode.split()[0].lower()
    return bool(re.search(rf"\b{re.escape(town)}\b", text) or re.search(rf"\b{re.escape(district)}\b", text))


def run_policy(state: dict, analysis: TurnAnalysis) -> PolicyResult:
    run = _Run(state, analysis)
    run.apply()
    run.advance()
    if run.s["step"] == "C1_PICK" and not run.quick:
        ds = get_dataset()
        run.quick = [ds.by_id(pid).property_name + ", " + ds.by_id(pid).town for pid in run.s["candidates"]]
    return PolicyResult(updates=run.s, lines=run.lines, cards=run.cards, quick_replies=run.quick, checks=run.checks)


def yes_no_from_text(text: str) -> str | None:
    return parse_yes_no(text)
