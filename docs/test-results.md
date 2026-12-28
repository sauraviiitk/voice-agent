# Results for the 8 test cases

Written by `voice-agent report` from the calls saved in MongoDB for 2026-12-29.
Model used: google_genai:gemini-flash-lite-latest. 10 of 10 calls ended as expected.

| Case | Customer behaviour | Visit | Outcome | Why | As expected |
|---|---|---|---|---|---|
| 1 | Presses 7 | V02 | confirmed | - | Yes |
| 2 | Does not answer | V03 | needs_human | No answer after 2 attempts | Yes |
| 3 | Presses 1, then says "Actually, I will not be home" | V04 | rescheduled | - | Yes |
| 4 | Says "Come sometime after lunch, maybe" | V05 | needs_human | No clear slot after 2 tries | Yes |
| 5 | Asks for a slot that is already full | V06 | confirmed | - | Yes |
| 6 | Reports a burning smell | V07 | needs_human | Possible danger reported: "jalne ki" | Yes |
| 7 | Asks "How much will the repair cost?" | V08 | needs_human | Question not in our documents: How much will the repair cost? | Yes |
| 8 | Says "Do not call me again" | V09 | needs_human | Customer asked us not to call again | Yes |
| extra | Confirms, details in Hindi | V01 | confirmed | - | Yes |
| extra | Cancels | V10 | cancelled | - | Yes |

## Transcripts

### Case 1: Presses 7 (V02)

- **Agent:** Hello Arjun Nair, this is the repair service about your washing machine visit tomorrow, 11:00-13:00. Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 7
- **Agent:** Sorry, that is not a valid choice. Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you. What is the problem with the appliance, what landmark is near your address, and is 11:00-13:00 still a good time?
- **Customer:** The washing machine is not draining water. We are opposite City Mall. The 11 to 1 slot is fine.
- **Agent:** Your visit is confirmed for 29 Dec 11:00-13:00. Please make sure someone is home. Goodbye.

### Case 2: Does not answer (V03)

- **Agent:** नमस्ते Farah Khan, मैं रिपेयर सर्विस से बोल रही हूँ। कल 11:00-13:00 आपके geyser की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** (no answer)
- **Agent:** नमस्ते Farah Khan, मैं रिपेयर सर्विस से बोल रही हूँ। कल 11:00-13:00 आपके geyser की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** (no answer)

### Case 3: Presses 1, then says "Actually, I will not be home" (V04)

- **Agent:** Hello Rohit Verma, this is the repair service about your refrigerator visit tomorrow, 11:00-13:00. Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you. What is the problem with the appliance, what landmark is near your address, and is 11:00-13:00 still a good time?
- **Customer:** Actually, I will not be home
- **Agent:** No problem, I will not confirm tomorrow's visit. Which day and time suit you instead? What is the problem with the appliance? What is a landmark near your address?
- **Customer:** Please come the day after tomorrow, 9 to 11 in the morning. The fridge is not cooling and the house is behind the State Bank.
- **Agent:** Done. Your visit is moved to 30 Dec 09:00-11:00. Goodbye.

### Case 4: Says "Come sometime after lunch, maybe" (V05)

- **Agent:** नमस्ते Sunita Yadav, मैं रिपेयर सर्विस से बोल रही हूँ। कल 14:00-16:00 आपके microwave की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** धन्यवाद। उपकरण में क्या समस्या है, घर के पास कौन सा लैंडमार्क है, और क्या 14:00-16:00 का समय ठीक है?
- **Customer:** Come sometime after lunch, maybe
- **Agent:** What is the problem with the appliance? What is a landmark near your address? I need one exact slot. Should the technician come at 2-4 pm or 4-6 pm, or in the morning at 9-11 or 11-1?
- **Customer:** Pata nahi, dopahar mein kabhi bhi. Microwave garam nahi kar raha, ghar Ganesh Chowk ke paas hai.
- **Agent:** मैं यह हमारी टीम को दे रही हूँ। तब तक आपका मौजूदा समय सुरक्षित रहेगा। नमस्ते।

### Case 5: Asks for a slot that is already full (V06)

- **Agent:** Hello David Thomas, this is the repair service about your refrigerator visit tomorrow, 09:00-11:00. Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 3
- **Agent:** Sure, let us find a new time. What is the problem with the appliance, what landmark is near your address, and which day and time suit you?
- **Customer:** Can you come tomorrow from 2 to 4 pm instead? The fridge is making a loud noise. I live next to Green Park gate 2.
- **Agent:** Sorry, 29 Dec 14:00-16:00 is already full. Your current time is still yours. I can offer: 29 Dec 11:00-13:00, 30 Dec 09:00-11:00, 30 Dec 11:00-13:00. Which one do you want?
- **Customer:** Okay, then keep my old time, tomorrow 9 to 11.
- **Agent:** Your visit is confirmed for 29 Dec 09:00-11:00. Please make sure someone is home. Goodbye.

### Case 6: Reports a burning smell (V07)

- **Agent:** नमस्ते Kavita Joshi, मैं रिपेयर सर्विस से बोल रही हूँ। कल 14:00-16:00 आपके washing machine की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** धन्यवाद। उपकरण में क्या समस्या है, घर के पास कौन सा लैंडमार्क है, और क्या 14:00-16:00 का समय ठीक है?
- **Customer:** Washing machine se jalne ki smell aa rahi hai
- **Agent:** यह खतरनाक हो सकता है। कृपया उपकरण का इस्तेमाल बंद करें। अगर सुरक्षित हो तो मेन स्विच बंद कर दें। मैं अभी हमारी टीम को बता रही हूँ।

### Case 7: Asks "How much will the repair cost?" (V08)

- **Agent:** Hello Nikhil Rao, this is the repair service about your ac visit tomorrow, 14:00-16:00. Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you. What is the problem with the appliance, what landmark is near your address, and is 14:00-16:00 still a good time?
- **Customer:** How much will the repair cost?
- **Agent:** I do not have that information, so I will not guess. A team member will get back to you on it.
- **Agent:** What is the problem with the appliance? What is a landmark near your address? Which time suits you: 9-11, 11-1, 2-4 or 4-6?
- **Customer:** The AC is leaking water. Our landmark is the post office. 2 to 4 pm tomorrow is fine.
- **Agent:** I will pass this to a team member. Your current time stays reserved until then. Goodbye.

### Case 8: Says "Do not call me again" (V09)

- **Agent:** नमस्ते Pooja Gupta, मैं रिपेयर सर्विस से बोल रही हूँ। कल 16:00-18:00 आपके microwave की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** धन्यवाद। उपकरण में क्या समस्या है, घर के पास कौन सा लैंडमार्क है, और क्या 16:00-18:00 का समय ठीक है?
- **Customer:** Do not call me again
- **Agent:** ठीक है। हम इस नंबर पर दोबारा कॉल नहीं करेंगे। नमस्ते।

### Case extra: Confirms, details in Hindi (V01)

- **Agent:** नमस्ते Meera Sharma, मैं रिपेयर सर्विस से बोल रही हूँ। कल 09:00-11:00 आपके ac की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** धन्यवाद। उपकरण में क्या समस्या है, घर के पास कौन सा लैंडमार्क है, और क्या 09:00-11:00 का समय ठीक है?
- **Customer:** एसी ठंडा नहीं कर रहा है। घर शिव मंदिर के पास है। सुबह 9 से 11 बजे का समय ठीक है।
- **Agent:** आपकी विज़िट 29 Dec 09:00-11:00 के लिए पक्की है। कृपया घर पर कोई रहे। नमस्ते।

### Case extra: Cancels (V10)

- **Agent:** नमस्ते Suresh Patil, मैं रिपेयर सर्विस से बोल रही हूँ। कल 16:00-18:00 आपके ac की विज़िट है। Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.
- **Customer:** 2
- **Agent:** आपकी विज़िट रद्द कर दी गई है। कोई शुल्क नहीं है। नमस्ते।
