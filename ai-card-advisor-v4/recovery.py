"""Short, deterministic prompts for recovery and paired profile capture."""
import re
REPEAT="Sorry, I couldn't hear you clearly. Could you repeat that?"
CLARIFY="I couldn't verify that. Could you rephrase your question?"
SLOT="A customer executive can call you. What callback time suits you best, morning, afternoon, evening or the weekend?"
PAIR="What’s your age, and are you salaried, self-employed, a student or retired?"
REVIEW="Please review your callback time on screen and confirm if it works for you."
NAME="What first name should I use for the callback?"
PROMPTS={
 REPEAT:("माफ़ कीजिए, मुझे ठीक से सुनाई नहीं दिया। फिर से कहेंगे?","माफ करा, मला नीट ऐकू आलं नाही. पुन्हा सांगाल का?","Sorry, mujhe clearly sunai nahi diya. Ek baar repeat karenge?"),
 CLARIFY:("मैं इसकी पुष्टि नहीं कर पाई। क्या आप अपना सवाल दूसरे शब्दों में पूछेंगे?","मला याची खात्री करता आली नाही. प्रश्न जरा वेगळ्या शब्दांत विचाराल का?","Main ye verify nahi kar paayi. Aap sawaal thoda alag tareeke se poochhenge?"),
 SLOT:("हमारे अधिकारी आपको कॉल कर सकते हैं। सुबह, दोपहर, शाम या वीकेंड में कौन सा समय ठीक रहेगा?","आमचे प्रतिनिधी तुम्हाला फोन करू शकतात. सकाळ, दुपार, संध्याकाळ की शनिवार-रविवार, तुम्हाला कधी वेळ आहे?","Executive aapko call kar sakte hain. Morning, afternoon, evening ya weekend, kab convenient hai?"),
 PAIR:("आपकी उम्र कितनी है और आप क्या काम करते हैं?","तुमचं वय किती आहे आणि तुम्ही काय काम करता?","Aapki age kya hai aur aap kya kaam karte hain?"),
 REVIEW:("स्क्रीन पर कॉल का समय देखकर पुष्टि कर दीजिए।","स्क्रीनवर फोनची वेळ तपासून पुष्टी करा.","Screen par callback ka time check karke confirm kar dijiye."),
 NAME:("कॉल के लिए आपका नाम क्या लिखूँ?","फोनसाठी तुमचं नाव काय लिहू?","Callback ke liye aapka naam kya likhun?")}
def local(text,lang):
    if text in PROMPTS and lang in ('Hindi','Marathi','Hinglish'):
        return PROMPTS[text][('Hindi','Marathi','Hinglish').index(lang)]
    return text
def slot(text):
    for pattern,value in [('weekend|saturday|sunday|वीकेंड|सप्ताहांत|शनिवार|रविवार','weekend'),('morning|subah|sakal|सुबह|सकाळ','weekday_morning'),('afternoon|dopahar|दोपहर|दुपार','weekday_afternoon'),('evening|shaam|sham|शाम|संध्याकाळ','weekday_evening')]:
        if re.search(pattern,text,re.I):return value
