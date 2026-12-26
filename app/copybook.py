"""Reviewed wording is separate from the intent classifier and action executor."""

LANGS = ["en", "hi", "hinglish", "ta"]
COPY = {
    "review_ack": [
        "Your delivery request needs a team review. I’ve passed it to our operations team. Any existing booking remains in place until a change is confirmed.",
        "आपके डिलीवरी अनुरोध की समीक्षा ज़रूरी है। मैंने इसे हमारी संचालन टीम को भेज दिया है। बदलाव की पुष्टि होने तक मौजूदा बुकिंग बनी रहेगी।",
        "Aapki delivery request team review karegi. Maine operations team ko bhej diya hai. Change confirm hone tak existing booking rahegi.",
        "உங்கள் விநியோகக் கோரிக்கையை எங்கள் குழு பரிசீலிக்கும். மாற்றம் உறுதியாகும் வரை தற்போதைய முன்பதிவு தொடரும்.",
    ],
    "review_pending": [
        "I’ve added your message to the team’s review. They can help with the next step.",
        "आपका संदेश टीम की समीक्षा में जोड़ दिया है। टीम आगे मदद कर सकती है।",
        "Aapka message team ke review mein add kar diya hai. Team aage help karegi.",
        "உங்கள் செய்தியை குழுவின் பரிசீலனையில் சேர்த்துள்ளேன். அடுத்த கட்டத்தில் குழு உதவும்.",
    ],
    "CUSTOMER_NOT_REACHABLE": [
        "We missed you on our delivery attempt.",
        "डिलीवरी के समय आपसे संपर्क नहीं हो पाया।",
        "Delivery ke waqt aapse contact nahi ho paaya.",
        "விநியோகத்தின் போது உங்களைத் தொடர்புகொள்ள முடியவில்லை.",
    ],
    "FUTURE_DELIVERY_REQUESTED": [
        "You asked for delivery later.",
        "आपने बाद में डिलीवरी के लिए कहा था।",
        "Aapne baad mein delivery maangi thi.",
        "பிறகு விநியோகிக்கக் கேட்டிருந்தீர்கள்.",
    ],
    "ADDRESS_ISSUE": [
        "We couldn’t locate the delivery address.",
        "हमें पता ढूँढने में दिक्कत हुई।",
        "Delivery address nahi mila.",
        "முகவரியைக் கண்டுபிடிக்க முடியவில்லை.",
    ],
    "CUSTOMER_REFUSED": [
        "The parcel was declined. Do you still want it or should we return it?",
        "पार्सल स्वीकार नहीं हुआ। क्या आप इसे लेना चाहते हैं या वापस भेजना है?",
        "Parcel accept nahi hua. Aapko chahiye ya return karna hai?",
        "பார்சல் ஏற்கப்படவில்லை. உங்களுக்கு வேண்டுமா அல்லது திருப்பி அனுப்பலாமா?",
    ],
    "COD_NOT_READY": [
        "Cash wasn’t ready. Would you like an online payment link or a later delivery?",
        "नकद उपलब्ध नहीं था। ऑनलाइन भुगतान का लिंक चाहिए या बाद में डिलीवरी?",
        "Cash ready nahi tha. Online payment link chahiye ya baad mein delivery?",
        "பணம் தயாராக இல்லை. இணையவழி கட்டண இணைப்பு வேண்டுமா அல்லது பிறகு விநியோகிக்கலாமா?",
    ],
    "when": [
        "Which day and slot work for you? Choose today through three days ahead, except Sunday, in the morning, afternoon or evening.",
        "किस दिन और समय पर? आज से अगले तीन दिन तक, रविवार छोड़कर। सुबह, दोपहर या शाम चुनें।",
        "Kaunsa din aur slot? Aaj se agle 3 din tak, Sunday chhodkar. Subah, dopahar ya shaam?",
        "இன்று முதல் மூன்று நாட்களுக்குள் ஞாயிறு தவிர எந்த நாள் வசதி? காலை, மதியம் அல்லது மாலை?",
    ],
    "address": [
        "Please send your house number and street, a nearby landmark and six-digit pincode.",
        "मकान नंबर, गली, पास की पहचान और छह अंकों का पिनकोड भेजें।",
        "House number, street, paas ka landmark aur 6 digit pincode bhejiye.",
        "வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்.",
    ],
    "badpin": [
        "That pincode can’t be used. Please send another six-digit delivery pincode.",
        "यह पिनकोड उपलब्ध नहीं है। दूसरा छह अंकों का पिनकोड भेजें।",
        "Yeh pincode use nahi ho sakta. Doosra 6 digit pincode bhejiye.",
        "இந்த அஞ்சல் குறியீட்டைப் பயன்படுத்த முடியாது. வேறு ஆறு இலக்க குறியீட்டை அனுப்பவும்.",
    ],
    "denial": [
        "Could someone else have ordered it? If you want it returned, please say so.",
        "क्या किसी और ने ऑर्डर किया हो सकता है? वापस भेजना हो तो बताएं।",
        "Kya kisi aur ne order kiya tha? Return karna ho toh batayein.",
        "வேறு யாராவது ஆர்டர் செய்திருக்கலாமா? திருப்பி அனுப்ப வேண்டுமெனில் சொல்லுங்கள்.",
    ],
    "policy": [
        "I can’t promise refunds, discounts, free delivery or an exact arrival time. Would you like another attempt or a return?",
        "रिफंड, छूट, मुफ्त डिलीवरी या सही समय का वादा नहीं कर सकते। दोबारा डिलीवरी चाहिए या वापसी?",
        "Refund, discount, free delivery ya exact time ka promise nahi kar sakte. Re-attempt ya return?",
        "பணம் திருப்புதல், தள்ளுபடி, இலவச விநியோகம் அல்லது நேர உறுதி தர முடியாது. மறுமுயற்சியா, திருப்பி அனுப்பவா?",
    ],
    "redirect": [
        "I can help with this delivery. Would you like another attempt, an address change or a return?",
        "मैं डिलीवरी में मदद कर सकता हूँ। दोबारा डिलीवरी, पता बदलना या वापसी?",
        "Main delivery mein help kar sakta hoon. Re-attempt, address change ya return?",
        "விநியோகத்திற்கு உதவ முடியும். மறுமுயற்சி, முகவரி மாற்றம் அல்லது திருப்பி அனுப்ப வேண்டுமா?",
    ],
    "abuse": [
        "Sorry for the trouble. I’ll close this chat. You can request the support desk here.",
        "परेशानी के लिए खेद है। चैट बंद कर रहे हैं। यहीं सहायता टीम से संपर्क कर सकते हैं।",
        "Pareshani ke liye sorry. Chat band kar rahe hain. Yahin support team se baat kar sakte hain.",
        "சிரமத்திற்கு மன்னிக்கவும். உரையாடலை முடிக்கிறேன். இங்கே உதவிக் குழுவை அணுகலாம்.",
    ],
    "confirm": [
        "Please confirm “{detail}”. Reply yes or send a correction.",
        "पुष्टि करें “{detail}”। हाँ लिखें या सुधार बताएं।",
        "Confirm karein “{detail}”. Haan likhein ya correction bhejein.",
        "“{detail}” என்பதை உறுதி செய்யவும். ஆம் அல்லது திருத்தத்தை அனுப்பவும்.",
    ],
    "return": [
        "return this parcel to sender",
        "पार्सल वापस भेजें",
        "parcel ko return karein",
        "பார்சலைத் திருப்பி அனுப்பவும்",
    ],
    "payment": [
        "request a prepaid payment link",
        "ऑनलाइन भुगतान लिंक भेजें",
        "online payment link bhejein",
        "கட்டண இணைப்பைக் கோரவும்",
    ],
    "morning": ["morning", "सुबह", "subah", "காலை"],
    "afternoon": ["afternoon", "दोपहर", "dopahar", "மதியம்"],
    "evening": ["evening", "शाम", "shaam", "மாலை"],
    "scheduled": [
        "Re-attempt scheduled for {detail}.",
        "दोबारा डिलीवरी तय हुई है। {detail}।",
        "Re-attempt schedule hua hai, {detail}.",
        "மறு விநியோகம் திட்டமிடப்பட்டது. {detail}.",
    ],
    "returned": [
        "Return to sender confirmed.",
        "वापसी की पुष्टि हो गई।",
        "Return confirm ho gaya.",
        "திருப்பி அனுப்புவது உறுதியானது.",
    ],
    "updated": [
        "The delivery address has been updated.",
        "डिलीवरी का पता बदल दिया गया है।",
        "Delivery address update ho gaya.",
        "விநியோக முகவரி மாற்றப்பட்டது.",
    ],
    "prepaid": [
        "The payment link was issued. Payment is pending.",
        "भुगतान लिंक भेजा गया। भुगतान बाकी है।",
        "Payment link bheja gaya. Payment pending hai.",
        "கட்டண இணைப்பு அனுப்பப்பட்டது. கட்டணம் நிலுவையில் உள்ளது.",
    ],
    "uncertain": [
        "I couldn’t verify the update. The desk will need to check it.",
        "बदलाव की पुष्टि नहीं हुई। टीम को जाँच करनी होगी।",
        "Update verify nahi hua. Team ko check karna hoga.",
        "மாற்றத்தை உறுதி செய்ய முடியவில்லை. குழு சரிபார்க்க வேண்டும்.",
    ],
    "reminder": [
        "Do you still need help with your parcel?",
        "क्या पार्सल के लिए अभी भी मदद चाहिए?",
        "Parcel ke liye abhi bhi help chahiye?",
        "பார்சலுக்கு இன்னும் உதவி வேண்டுமா?",
    ],
    "payment_dispute": [
        "I’ve asked the desk to check your payment. Please don’t pay again while they review it.",
        "मैंने टीम से भुगतान जाँचने को कहा है। जाँच पूरी होने तक दोबारा भुगतान न करें।",
        "Maine team se payment check karne ko kaha hai. Tab tak dobara pay mat kijiye.",
        "பணம் செலுத்தியதைச் சரிபார்க்கக் குழுவிடம் கேட்டுள்ளேன். அதுவரை மீண்டும் பணம் செலுத்த வேண்டாம்.",
    ],
    "desk": [
        "I’ve asked the operations desk to review this.",
        "टीम से जाँच करने के लिए कहा गया है।",
        "Team ko check karne ke liye bola hai.",
        "குழுவிடம் சரிபார்க்கக் கேட்டுள்ளேன்.",
    ],
}


def say(case, name, **kwargs):
    return COPY[name][LANGS.index(case["lang"])].format(**kwargs)


def opening(case):
    reason = case["reason"]
    result = say(case, reason)
    if reason in ("CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED"):
        result += " " + say(case, "when")
    elif reason == "ADDRESS_ISSUE":
        result += " " + say(case, "address")
    return result
