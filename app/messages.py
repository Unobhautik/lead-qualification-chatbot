"""Every scripted line from flowchart.png lives here, word for word.

The LLM never writes these, so a prompt injection cannot change a closing
message, the £1M rule wording or the call back promise.
"""
from app.config import OFFICE_PHONE
from app.parsing import format_gbp

GREETING = "Hello, welcome to Ashcombe & Rowe Estates. How may I help you?"
ASK_NAME = "Can I get your name?"
BUY_OR_SELL = "Are you looking to buy or sell a home?"
SPECIFIC_PROPERTY = "Do you have a specific property in mind?"
NEW_BUILD_OR_RESALE = "Are you looking for a new-build or a resale home?"
ASK_BUDGET = "What is your budget?"
ASK_POSTCODE_BUYER = "What is the postcode of your location of interest?"
ASK_POSTCODE_SELLER = "What is your postcode?"
WHICH_PROPERTY = "Which property is it?"
PROPERTY_NOT_FOUND_RETRY = "I couldn't find that property. Could you give me its name or address once more?"
PROPERTY_NOT_FOUND_FINAL = "Sorry, I still couldn't find that property in our listings, so let's look more widely."
PROPERTY_GONE = "Sorry, that one's gone. I can help you find a similar home. What's your budget?"
ASK_PHONE = "Can I get your phone number?"
ASK_EMAIL = "Can I get your email address?"
CALL_BACK = (
    "Someone will get in touch within 24 hours via phone or email. "
    "Is there anything else I can help you with?"
)
REASSIST = "How can I help you?"
GOODBYE = "Thank you for chatting with us. Goodbye."

_OFFICE = f"You can reach our office on {OFFICE_PHONE}."
M1 = f"Sorry, we don't cater to new-build properties under £1 million. {_OFFICE} Goodbye."
M2 = f"Sorry, we don't cater to the postcode you provided. {_OFFICE} Goodbye."
M3 = f"Sorry, we have no available homes matching your requirements right now. {_OFFICE} Goodbye."
CLOSING = {"M1": M1, "M2": M2, "M3": M3}

NOT_IN_DATA = f"I'm sorry, I don't have that information. Please call our office on {OFFICE_PHONE} and the team will help."
OFF_TOPIC = (
    "I can only help with buying or selling a home with Ashcombe & Rowe Estates, "
    "or questions about our agency and listings."
)
PERSONAL = (
    "I'm sorry to hear that, I hope you feel better soon. I can only help with buying or selling "
    "a home with Ashcombe & Rowe Estates, so for anything health related please speak to a doctor or call 111."
)
LLM_DOWN_SIDE = f"I can't look that up right now. Please call our office on {OFFICE_PHONE}."

# polite re-asks for invalid input
INVALID = {
    "budget": "Sorry, I didn't catch an amount there. Could you give your budget in pounds, for example £1.5m or 950,000?",
    "budget_conflict": "I noticed more than one amount there. What is your budget? Please give a single figure.",
    "budget_ambiguous": "Just to be sure, is that in millions? Please give the full amount, for example £1.5m.",
    "postcode": "That doesn't look like a valid UK postcode. Could you share the full postcode, for example GU5 7AQ?",
    "postcode_partial": "Could you share the full postcode, for example SW3 3RB rather than just SW3?",
    "phone": "That doesn't look like a valid phone number. Could you share it again, for example 07911 123456?",
    "email": "That doesn't look like a valid email address. Could you check it and send it again?",
    "yes_no": "Sorry, was that a yes or a no?",
    "buy_sell": "Sorry, I didn't catch that. Are you looking to buy or to sell?",
    "category": "Sorry, I didn't catch that. Would you like a new-build or a resale home?",
    "pick": "Sorry, I didn't catch which one. You can reply with the number from the list.",
    "name": "Sorry, I didn't catch your name. What should I call you?",
}
TOO_MANY_TRIES = f"If it's easier, you can also call our office on {OFFICE_PHONE}."
CONTACT_REFUSED_ONCE = (
    "We only use your details so a negotiator can call you back about this enquiry. "
)
CONTACT_REFUSED_FINAL = f"No problem. You can reach our office any time on {OFFICE_PHONE}. Thank you for chatting with us. Goodbye."


def greet_name(name: str | None) -> str:
    return f"Nice to meet you, {name}." if name else "No problem."


def listing_line(i: int, card: dict) -> str:
    beds = f"{card['bedrooms']} bed"
    return f"{i}. {card['name']}: {beds}, {format_gbp(card['price_gbp'])}"


def matches_intro(n: int, category: str) -> str:
    kind = "new-build" if category == "new_build" else "resale"
    noun = "home" if n == 1 else "homes"
    return f"Good news, we have {n} available {kind} {noun} that match:"


def property_details(card: dict) -> str:
    kind = "new-build" if card["category"] == "new_build" else "resale"
    return (
        f"Good news, {card['name']} is available. It's a {card['bedrooms']} bedroom {kind} "
        f"{card['type'].lower()} priced at {format_gbp(card['price_gbp'])}."
    )


def property_gone(card: dict, budget_known: bool) -> str:
    state = "sold" if card["status"] == "sold" else "under offer"
    if budget_known:
        return f"{card['name']} is {state}. Sorry, that one's gone. I can help you find a similar home."
    return f"{card['name']} is {state}. {PROPERTY_GONE}"


def pick_one(cards: list[dict]) -> str:
    def label(c: dict) -> str:
        where = c["address"] if c["address"].startswith(c["name"]) else f"{c['name']}, {c['address']}"
        return f"{where}, {c['town']} {c['postcode']}"

    lines = [f"{i}. {label(c)}" for i, c in enumerate(cards, 1)]
    return "I found a few properties that match. Which one do you mean?\n" + "\n".join(lines)


def saved_contact(phone_masked: str, email_masked: str) -> str:
    return f"I'll use the phone number ({phone_masked}) and email ({email_masked}) you already gave us."
