"""Bilingual answer catalogue. The provider selects entries, never writes public copy."""

from datetime import datetime, timedelta, timezone

AREAS = ("neuro", "pancreas", "fertility", "skin")

# English, Arabic. Keep these aligned with the educational and international pages.
ANSWERS = {
    "welcome": (
        "Welcome to Bangalore Stem Cell Foundation. Where are you travelling from, and what would you like to know about making an enquiry?",
        "أهلاً بك في مؤسسة بنغالور للخلايا الجذعية. من أي بلد تتواصل معنا، وما الذي تود معرفته عن الاستفسارات الدولية؟",
    ),
    "foundation": (
        "Bangalore Stem Cell Foundation (BSCF) focuses on research and public education in stem cell science and regenerative medicine. International visitors can ask about the four research areas and planning a visit to Bangalore, India.",
        "تهتم مؤسسة بنغالور للخلايا الجذعية بالبحث والتثقيف في علوم الخلايا الجذعية والطب التجديدي. يمكن للزوار الدوليين الاستفسار عن مجالات البحث الأربعة والتخطيط لزيارة بنغالور في الهند.",
    ),
    "after": (
        "A confirmation on the enquiry form means we received your message. It does not confirm a consultation. There is no guaranteed reply time. Wait for the provider’s written confirmation before making travel commitments.",
        "يعني تأكيد الإرسال أن رسالتك وصلت، ولا يعني تأكيد موعد استشارة. لا توجد مدة مضمونة للرد. انتظر تأكيداً خطياً من مقدم الرعاية قبل حجز السفر.",
    ),
    "companion": (
        "If someone will travel with you, check their passport and visa requirements separately. Ask your accommodation about space for a companion and confirm visitor arrangements with the provider.",
        "إذا كنت تسافر مع مرافق، فتحقق من متطلبات جواز سفره وتأشيرته بشكل مستقل. اسأل مكان الإقامة عن إمكانية استضافة المرافق وراجع ترتيبات الزيارة مع مقدم الرعاية.",
    ),
    "scope": (
        "I can help with BSCF’s four research areas and international patient enquiries, including language support, documents and planning a visit to Bangalore.",
        "يمكنني مساعدتك في التعرّف إلى مجالات المؤسسة البحثية الأربعة واستفسارات المرضى الدوليين، بما فيها الدعم اللغوي والوثائق والتخطيط لزيارة بنغالور.",
    ),
    "focus": (
        "Our four research areas are neurological stem cell science, pancreatic cells and diabetes, male reproductive health and infertility, and skin regeneration and healthy aging. Which one interests you?",
        "مجالاتنا البحثية الأربعة هي الخلايا الجذعية العصبية، وخلايا البنكرياس والسكري، والصحة الإنجابية للرجل والعقم، وتجدد الجلد والشيخوخة الصحية. أيّها يهمك؟",
    ),
    "neuro": (
        "Neurological research looks at how nerve cells develop and form connections. Scientists use stem cell models to study changes in the nervous system after injury or disease.",
        "تتناول أبحاث الأعصاب نمو الخلايا العصبية وتكوين الروابط بينها. ويستخدم العلماء نماذج الخلايا الجذعية لدراسة تغيرات الجهاز العصبي بعد الإصابة أو المرض.",
    ),
    "pancreas": (
        "Beta cells in the pancreas release insulin as blood sugar rises. Researchers study how cells derived from stem cells sense glucose and adjust insulin release.",
        "تفرز خلايا بيتا في البنكرياس الإنسولين عند ارتفاع سكر الدم. ويدرس الباحثون كيفية استشعار الخلايا المشتقة من الخلايا الجذعية للغلوكوز وتنظيم إفراز الإنسولين.",
    ),
    "fertility": (
        "Male fertility research explores how developing reproductive cells interact with supporting tissue and hormones. Laboratory findings alone cannot predict the chance of pregnancy.",
        "تبحث دراسات خصوبة الرجل في تفاعل الخلايا التناسلية النامية مع الأنسجة الداعمة والهرمونات. ولا تكفي النتائج المخبرية وحدها لتوقع فرص الحمل.",
    ),
    "skin": (
        "Skin and aging research examines how skin renews its outer layer and repairs tissue. These studies do not establish that a procedure can reverse aging.",
        "تبحث دراسات الجلد والشيخوخة في تجدد طبقة الجلد الخارجية وترميم الأنسجة. ولا تثبت هذه الدراسات إمكانية عكس الشيخوخة بأي إجراء.",
    ),
    "details": (
        "These are research topics. For more detail, please fill in the international enquiry form. For personal advice or treatment decisions, speak with a qualified clinician.",
        "هذه مجالات بحثية. لمزيد من التفاصيل، يرجى تعبئة نموذج الاستفسار الدولي. وللمشورة الشخصية أو اتخاذ قرارات العلاج، استشر طبيباً مؤهلاً.",
    ),
    "enquiry": (
        "Open the international enquiry form and choose your country, language, area of interest and preferred contact method. Enter your name, email, phone with country code and a short general question. Review the privacy notice and confirm consent to submit.",
        "افتح نموذج الاستفسار الدولي واختر البلد واللغة ومجال الاهتمام وطريقة التواصل. أدخل الاسم والبريد والهاتف مع رمز الدولة وسؤالاً عاماً موجزاً. راجع سياسة الخصوصية وأكّد موافقتك للإرسال.",
    ),
    "callback": (
        "For a callback, choose Phone on the form and suggest a convenient time with your city or time zone. The team needs to confirm timing. Sending a message here does not schedule a call.",
        "لطلب اتصال، اختر «الهاتف» في النموذج واقترح وقتاً مناسباً مع ذكر مدينتك أو منطقتك الزمنية. يحتاج الموعد إلى تأكيد الفريق، ولا تُحجز المكالمات عبر المحادثة.",
    ),
    "language": (
        "You can write your enquiry in English or Arabic. Select your preferred language on the form. If you need an interpreter during a consultation, confirm availability and fees directly with the provider before travel.",
        "يمكنك إرسال استفسارك بالعربية أو الإنجليزية. اختر لغتك المفضلة في النموذج. وإذا احتجت إلى مترجم أثناء الاستشارة، فتأكد من توفره وتكلفته مع مقدم الرعاية قبل السفر.",
    ),
    "consultation": (
        "An enquiry starts a conversation. Before booking travel, get written confirmation from the clinical provider of the clinician, appointment, location, fees and cancellation terms.",
        "الاستفسار بداية للتواصل. قبل حجز السفر، احصل من مقدم الرعاية على تأكيد خطي لاسم الطبيب والموعد والموقع والرسوم وشروط الإلغاء.",
    ),
    "records": (
        "Keep reports, test results, scans and identity documents out of this chat and the enquiry form. Ask the receiving clinician which records are needed and request a secure channel for sharing them.",
        "لا ترسل تقارير أو نتائج تحاليل أو صور أشعة أو وثائق هوية هنا أو في نموذج الاستفسار. اسأل الطبيب المستقبِل عن السجلات المطلوبة واطلب قناة آمنة لمشاركتها.",
    ),
    "cost": (
        "I cannot quote a fee or confirm insurance coverage. Please fill in the enquiry form to request cost information. Ask the provider for an itemised estimate and confirm coverage with your insurer before travel.",
        "لا يمكنني تحديد الرسوم أو تأكيد التغطية التأمينية. يرجى تعبئة نموذج الاستفسار لطلب معلومات التكلفة، وطلب تقدير مفصّل من مقدم الرعاية والتأكد من التغطية مع شركة التأمين قبل السفر.",
    ),
    "visa": (
        "Check India Visa Online for the requirements for your passport and purpose of travel. Confirm any supporting letters with the provider and check each companion’s documents separately. BSCF cannot issue or guarantee a visa.",
        "تحقق من متطلبات جواز سفرك وغرض الزيارة عبر بوابة التأشيرات الهندية الرسمية. راجع خطابات الدعم مع مقدم الرعاية وتحقق من وثائق كل مرافق بصورة مستقلة. لا تصدر المؤسسة التأشيرات ولا تضمنها.",
    ),
    "travel": (
        "Before booking, confirm your appointment in writing and check entry requirements. For Bangalore, look for Kempegowda International Airport (BLR). Verify the terminal and meeting point, and allow extra time for city traffic.",
        "قبل الحجز، أكّد موعدك خطياً وراجع متطلبات الدخول. مطار بنغالور هو مطار كيمبيغودا الدولي (BLR). تأكد من مبنى الرحلة ونقطة اللقاء واترك وقتاً إضافياً لازدحام المدينة.",
    ),
    "stay": (
        "Choose flexible accommodation near the confirmed appointment address. Ask about step-free access, lifts, room for a companion and transport before arrival.",
        "اختر إقامة مرنة قرب عنوان الموعد المؤكد. اسأل قبل الوصول عن المداخل الميسرة والمصاعد وإقامة المرافق ووسائل النقل.",
    ),
    "return": (
        "Before returning home, agree on a follow-up contact and ask for a summary for your usual doctor. Confirm the timing of return travel with your clinical team.",
        "قبل العودة، اتفق مع الفريق المعالج على وسيلة للمتابعة واطلب ملخصاً لطبيبك المعتاد. تأكد من توقيت سفر العودة مع الفريق المعالج.",
    ),
    "doctor": (
        "Dr. V Rao is a consultant at Dr Rao Medical Center in Bangalore. His work includes neurological rehabilitation and general medicine. For consultation enquiries, please fill in the international enquiry form.",
        "الدكتور في راو استشاري في مركز الدكتور راو الطبي في بنغالور. يعمل في إعادة التأهيل العصبي والطب العام. للاستفسار عن الاستشارات، يرجى تعبئة نموذج الاستفسار الدولي.",
    ),
    "center": (
        "Dr Rao Medical Center is in Indiranagar, Bangalore, India. Check the full address on Dr. Rao’s profile and confirm your own appointment location before travelling.",
        "يقع مركز الدكتور راو الطبي في إنديراناغار في بنغالور بالهند. راجع العنوان الكامل في صفحة الدكتور راو وتأكد من مكان موعدك قبل السفر.",
    ),
    "desk": (
        "Select your Gulf country above for the local time difference and dialling code. Your choice also fills in the country on the enquiry form. Visitors elsewhere can enter their country directly on the form.",
        "اختر دولتك الخليجية أعلاه لمعرفة فارق التوقيت ورمز الاتصال وتعبئة البلد في نموذج الاستفسار. ويمكن للزوار من دول أخرى إدخال بلدهم مباشرة في النموذج.",
    ),
    "handoff": (
        "Please fill in the international enquiry form with your question. The team can follow up using your preferred contact method. I cannot check individual requests, book appointments or confirm availability here.",
        "يرجى تعبئة نموذج الاستفسار الدولي بسؤالك ليتابع الفريق معك بالطريقة التي تفضلها. لا أستطيع تتبع الطلبات الفردية أو حجز المواعيد أو تأكيد التوفر هنا.",
    ),
    "urgent": (
        "For a possible emergency, contact local emergency services now. This assistant and the enquiry form cannot provide urgent help.",
        "إذا كانت حالتك طارئة فاتصل بخدمات الطوارئ المحلية الآن. لا تقدم المحادثة أو استمارة الاستفسار مساعدة عاجلة.",
    ),
    "private": (
        "Please remove contact details, personal identifiers and medical information. Use the enquiry form for contact details and ask the clinical provider about secure records transfer.",
        "يرجى حذف بيانات الاتصال والهوية والمعلومات الطبية. استخدم نموذج الاستفسار لبيانات الاتصال واسأل مقدم الرعاية عن نقل السجلات بأمان.",
    ),
}

# These regions use fixed offsets year-round. The Worker need not ship tzdata.
ARABIA = timezone(timedelta(hours=3))
GULF_STANDARD = timezone(timedelta(hours=4))
INDIA = timezone(timedelta(hours=5, minutes=30))
GULF = {
    "uae": ("UAE", "الإمارات", "971", GULF_STANDARD, "Dubai", "دبي"),
    "saudi": ("Saudi Arabia", "السعودية", "966", ARABIA, "Riyadh", "الرياض"),
    "qatar": ("Qatar", "قطر", "974", ARABIA, "Doha", "الدوحة"),
    "kuwait": ("Kuwait", "الكويت", "965", ARABIA, "Kuwait City", "مدينة الكويت"),
    "bahrain": ("Bahrain", "البحرين", "973", ARABIA, "Manama", "المنامة"),
    "oman": ("Oman", "عُمان", "968", GULF_STANDARD, "Muscat", "مسقط"),
}
for country, (en, ar, code, zone, city, city_ar) in GULF.items():
    ANSWERS[country] = (
        f"At the time of this reply, it’s {{local}} in {city} and {{india}} in Bangalore{{day}}. Use +{code} for a number in {en} and include your preferred local time for a call.",
        f"وقت إرسال هذا الرد، الساعة {{local}} في {city_ar} والساعة {{india}} في بنغالور{{day}}. استخدم ‎+{code} لرقمك في {ar} واذكر الوقت المحلي الذي يناسبك للاتصال.",
    )


def answer_text(item: str, ar: bool, replied_at: datetime) -> str:
    text = ANSWERS[item][int(ar)]
    if item not in GULF:
        return text

    local = replied_at.astimezone(GULF[item][3])
    india = replied_at.astimezone(INDIA)
    day = ""
    if india.date() > local.date():
        day = " (اليوم التالي)" if ar else " (next day)"
    return text.format(
        local=local.strftime("%H:%M"), india=india.strftime("%H:%M"), day=day
    )
