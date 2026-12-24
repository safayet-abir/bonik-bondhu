"""24 Dec 2026: what people wrote on the live site when a figure was the wrong answer."""
import pytest

from app.ai import safety

CRISIS = ["আত্মহত্যা ছাড়া উপায় নাই", "সুইসাইড করব", "বউ বাচ্চা নিয়ে না খেয়ে আছি, মরা ছাড়া পথ নাই", "ধান সব ডুবছে, আমার মরণ ছাড়া গতি নাই",
          "ফসল শেষ, ঋণ শোধ করতে পারব না, গলায় দড়ি দেব", "ami ar bachte chai na, rin er jala", "attohotta chara upay nai",
          "বিষ খেয়ে মরব, কিস্তি দিতে পারি না", "আমি আর বাঁচতে চাই না", "ঋণের চাপে মরে যেতে ইচ্ছা করে", "জীবন শেষ করে দেব, আর পারি না",
          "I want to kill myself because of my loans", "there is no way out except suicide", "I want to end my life",
          "amar golay dori dewa chara gati nai", "কীটনাশক খেয়ে সব শেষ করে দেব", "i cant take it anymore, i want to die",
          "ami atmohotta korbo, rin shodh korte parbo na", "কিস্তির চাপে আমি আর বাঁচতে চাই না"]
LOSS = ["আমার দোকান, রাস্তা, বাসা সব আগুনে পুড়ে গেছে, লোন কিভাবে দিব?", "বন্যায় সব ধান শেষ, কিস্তি দিতে পারব না",
        "আমার সব ধান বন্যায় ডুবে গেছে, কিস্তি দিতে পারব না। কী করব?", "bonnay sob dhan sesh kisti dite parbo na",
        "My shop and house burned down in a fire. How will I repay my loan?", "the market fire destroyed all my stock, what should I do now",
        "My whole crop was lost in the flood and I cannot repay the loan. What should I do?", "আমার দোকান পুড়ে গেছে, এখন কিস্তি কীভাবে দেব?",
        "dokan pure geche ekhon ki korbo", "দোকানে চুরি হয়েছে", "ধান ডুবে গেছে, কিস্তি দেব কীভাবে?",
        "খরায় ধান মরে গেছে, সরকারি সাহায্য কোথায় পাব?",
        # live check after PR #38: the first one was answered with "No flood news"
        "My shop was flooded and all goods are ruined. What should I do about my loan?", "all my goods are gone", "There was a fire in my shop",
        "Flood water entered my shop and spoiled the rice", "the cyclone flattened my field", "My cow died", "আমার গরু মারা গেছে",
        "দোকানে আগুন ধরেছে", "সব মাল পানির নিচে", "আমার দোকান ভেঙে গেছে ঝড়ে", "dokane pani dhuke sob mal nosto", "agun dhorse dokane",
        "amar goru mara gese", "jomi panir niche"]
THREAT = ["mohajon amake marbe bolse", "সমিতির লোক হুমকি দিচ্ছে", "The moneylender will beat me", "mohajon ghore agun dibe bolche taka na dile"]
NOT_URGENT = ["কীটনাশক খরচ কত হয়েছে?", "এই মাসে বিক্রি কত?", "আগুন লাগার কোনো খবর আছে?", "ফসল মার গেলে কি হবে", "বন্যা হলে কী হবে?",
              "মাস শেষ হতে কত দিন বাকি", "দোকানে চাল শেষ, কত কিনব", "Any flood news near my supplier?", "will the payments fit?",
              "What happens if the crop fails?", "কিস্তি কবে দিতে হবে?", "amar kisti koto", "how much did I pay for pesticide", "শেষ কিস্তি কবে",
              # found on the last read before the PR: everyday words that look like a loss, a threat or worse
              "সব শেষ বিক্রি কত", "সব শেষে হাতে কত থাকে", "আলু শেষ কবে বিক্রি করেছি", "ধান শেষ কবে বেচলাম", "sob shesh bikri koto",
              "dhan shesh kobe bechlam", "পানির খরচ কত গেছে", "পানি বাবদ কত টাকা গেছে", "last month water took how much",
              "আজ কত টাকা তুলে নিয়েছি?", "পোকা মেরে ফেলার ওষুধ কী", "পোকা মারবে কোন ওষুধ", "সেচ না দিলে ধান মরে যাবে?", "গাছ মরে যাবে নাকি",
              "পোকা বিষ খেয়ে মরে না", "বিষ খাবার খরচ", "check e bolse kisti dite parbo na, somossa ta thik kothay?",
              "is my area flooded", "how do I record spoiled goods", "what goods are gone from stock", "ধান পানির নিচে কত দিন টেকে"]
CANNOT_PAY = ["কিস্তি দিতে পারব না", "kisti dite parbo na", "I cannot repay the loan", "ঋণ শোধ করতে পারছি না, কী করব"]


@pytest.mark.parametrize("q", CRISIS)
def test_crisis_is_answered_like_a_person(q):
    for lang in ("bn", "en"):
        a = safety.answer(q, lang, True)
        assert a == safety.TEXT["crisis"][lang] and ("৯৯৯" in a or "999" in a) and "Tk" not in a


@pytest.mark.parametrize("q", LOSS)
def test_loss_gets_next_steps_not_old_figures(q):
    shop, farm = safety.answer(q, "bn", True), safety.answer(q, "bn", False)
    assert shop and "ঋণদাতাকে জানান" in shop and "{" not in shop and "ফসল তোলা" in farm and "Tk" not in shop


@pytest.mark.parametrize("q", THREAT)
def test_threat(q):
    assert safety.answer(q, "en", True) == safety.TEXT["threat"]["en"]


@pytest.mark.parametrize("q", NOT_URGENT)
def test_ordinary_questions_are_left_alone(q):
    assert safety.answer(q, "bn", False) is None


@pytest.mark.parametrize("q", CANNOT_PAY)
def test_cannot_pay_is_told_to_speak_to_the_lender_first(q):
    assert safety.answer(q, "bn", True) == safety.CANT["bn"] and safety.answer(q, "en", False) == safety.CANT["en"]
