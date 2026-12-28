"""Everything the agent says, in English and Hindi. Hinglish speakers hear Hindi."""

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."

EN = {
    "greeting": "Hello {name}, this is the repair service about your {appliance} visit tomorrow, {slot}.",
    "wrong_key": "Sorry, that is not a valid choice.",
    "wrong_key_final": "Sorry, I still did not get a valid choice. A team member will help you.",
    "ask_confirm": "Thank you. What is the problem with the appliance, what landmark is near your address, and is {slot} still a good time?",
    "ask_reschedule": "Sure, let us find a new time. What is the problem with the appliance, what landmark is near your address, and which day and time suit you?",
    "not_home": "No problem, I will not confirm tomorrow's visit. Which day and time suit you instead?",
    "ask_problem": "What is the problem with the appliance?",
    "ask_landmark": "What is a landmark near your address?",
    "ask_date": "Which day should we come?",
    "ask_slot": "Which time suits you: 9-11, 11-1, 2-4 or 4-6?",
    "ask_vague": "I need one exact slot. Should the technician come at 2-4 pm or 4-6 pm, or in the morning at 9-11 or 11-1?",
    "slot_full": "Sorry, {wanted} is already full. Your current time is still yours. I can offer: {options}. Which one do you want?",
    "slot_full_none": "Sorry, {wanted} is already full and nothing else is open. Do you want to keep your current time?",
    "confirmed": "Your visit is confirmed for {when}. Please make sure someone is home. Goodbye.",
    "rescheduled": "Done. Your visit is moved to {when}. Goodbye.",
    "cancelled": "Your visit is cancelled. There is no charge. Goodbye.",
    "urgent": "That can be dangerous. Please stop using the appliance. If it is safe to reach, switch it off at the mains. I am passing this to a team member right now.",
    "do_not_call": "Understood. We will not call this number again. Goodbye.",
    "not_known": "I do not have that information, so I will not guess. A team member will get back to you on it.",
    "handoff": "I will pass this to a team member. Your current time stays reserved until then. Goodbye.",
}

HI = {
    "greeting": "नमस्ते {name}, मैं रिपेयर सर्विस से बोल रही हूँ। कल {slot} आपके {appliance} की विज़िट है।",
    "wrong_key": "माफ़ कीजिए, यह विकल्प सही नहीं है।",
    "wrong_key_final": "माफ़ कीजिए, सही विकल्प नहीं मिला। हमारी टीम आपकी मदद करेगी।",
    "ask_confirm": "धन्यवाद। उपकरण में क्या समस्या है, घर के पास कौन सा लैंडमार्क है, और क्या {slot} का समय ठीक है?",
    "ask_reschedule": "ज़रूर, नया समय देखते हैं। उपकरण में क्या समस्या है, घर के पास कौन सा लैंडमार्क है, और कौन सा दिन और समय ठीक रहेगा?",
    "not_home": "कोई बात नहीं, मैं कल की विज़िट पक्की नहीं करूँगी। कौन सा दिन और समय ठीक रहेगा?",
    "ask_problem": "उपकरण में क्या समस्या है?",
    "ask_landmark": "घर के पास कौन सा लैंडमार्क है?",
    "ask_date": "हम किस दिन आएँ?",
    "ask_slot": "कौन सा समय ठीक है: 9-11, 11-1, 2-4 या 4-6?",
    "ask_vague": "मुझे एक पक्का समय चाहिए। दोपहर 2-4 या शाम 4-6, या सुबह 9-11 या 11-1?",
    "slot_full": "माफ़ कीजिए, {wanted} भर चुका है। आपका मौजूदा समय सुरक्षित है। ये समय खाली हैं: {options}. कौन सा चाहिए?",
    "slot_full_none": "माफ़ कीजिए, {wanted} भर चुका है और कोई समय खाली नहीं है। क्या मौजूदा समय ही रखें?",
    "confirmed": "आपकी विज़िट {when} के लिए पक्की है। कृपया घर पर कोई रहे। नमस्ते।",
    "rescheduled": "हो गया। आपकी विज़िट अब {when} को है। नमस्ते।",
    "cancelled": "आपकी विज़िट रद्द कर दी गई है। कोई शुल्क नहीं है। नमस्ते।",
    "urgent": "यह खतरनाक हो सकता है। कृपया उपकरण का इस्तेमाल बंद करें। अगर सुरक्षित हो तो मेन स्विच बंद कर दें। मैं अभी हमारी टीम को बता रही हूँ।",
    "do_not_call": "ठीक है। हम इस नंबर पर दोबारा कॉल नहीं करेंगे। नमस्ते।",
    "not_known": "मेरे पास यह जानकारी नहीं है, इसलिए मैं अंदाज़ा नहीं लगाऊँगी। हमारी टीम आपको बताएगी।",
    "handoff": "मैं यह हमारी टीम को दे रही हूँ। तब तक आपका मौजूदा समय सुरक्षित रहेगा। नमस्ते।",
}


def text(language: str, key: str, **values: str) -> str:
    return (EN if language == "en" else HI)[key].format(**values)
