"""Whole CS2 callouts only. Keep questions, negation and extra context intact."""
import unicodedata

LANGS = ("zh", "en", "ja", "ru", "fr", "ko")
INDEX = {lang: {} for lang in LANGS}


def key(text, lang):
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    text = " ".join(text.strip().rstrip(".!。").split())
    return text.replace(" ", "") if lang in ("zh", "ja", "ko") else text


def add(*columns):
    output = {lang: column.split("|")[0] for lang, column in zip(LANGS, columns)}
    for lang, column in zip(LANGS, columns):
        for phrase in column.split("|"):
            INDEX[lang][key(phrase, lang)] = output


add("别露头|不要露头|别peek", "Don't peek|Do not peek|No peeking", "顔を出さないで", "Не пикай", "Ne décale pas", "피킹하지 마")
add("小心身后|注意身后|小心背后", "Watch your back|Watch behind", "後ろに注意|後ろに気をつけて", "Осторожно сзади", "Attention derrière", "뒤 조심해")
add("保枪|保把枪", "Save your gun|Save the gun", "武器を温存して", "Сохрани оружие", "Garde ton arme", "총 세이브해")
add("保大狙|保狙|保AWP", "Save the AWP|Save AWP", "AWPを温存して", "Сохрани AWP", "Garde l'AWP", "AWP 세이브해")
add("下包|快下包|安包", "Plant the bomb|Plant|Plant it", "爆弾を設置して", "Ставь бомбу", "Pose la bombe", "폭탄 설치해")
add("拆包|快拆包|拆炸弹", "Defuse the bomb|Defuse|Defuse it", "爆弾を解除して", "Разминируй бомбу", "Désamorce la bombe", "폭탄 해체해")
add("我来拆包|我拆包|我来拆", "I'll defuse|I will defuse", "私が解除する", "Я разминирую", "Je désamorce", "내가 해체할게")
add("他在拆包|他正在拆包", "He's defusing|He is defusing", "敵が解除中", "Он разминирует", "Il désamorce", "적이 해체 중이야")
add("他在下包|他正在下包", "He's planting|He is planting", "敵が設置中", "Он ставит бомбу", "Il pose la bombe", "적이 설치 중이야")
add("帮我打闪|给我一颗闪", "Flash me in|Flash for me", "フラッシュを入れて", "Дай флешку", "Flash pour moi", "플래시 던져 줘")
add("架住这个点|架住这个角度", "Hold this angle", "この角度を見て", "Держи этот угол", "Tiens cet angle", "이 각 봐 줘")
add("别冲|不要前压|别前压", "Don't push|Do not push", "詰めないで", "Не пушь", "Ne pousse pas", "밀지 마")
add("掩护我", "Cover me", "援護して", "Прикрой меня", "Couvre-moi", "엄호해 줘")
add("我没子弹了|没子弹了", "I'm out of ammo|Out of ammo", "弾がない", "У меня нет патронов", "Je n'ai plus de munitions", "총알이 없어")
add("我需要一把枪|给我发把枪", "I need a weapon|I need a gun", "銃が欲しい", "Мне нужно оружие", "Il me faut une arme", "총이 필요해")
for site in ("A", "B"):
    add(f"别转{site}点|别转{site}|不要转{site}点", f"Don't rotate to {site}|Do not rotate to {site}",
        f"{site}にローテートしないで", f"Не перетягивайтесь на {site}", f"Ne tournez pas vers {site}", f"{site}로 돌지 마")
    add(f"转{site}点|转{site}|转去{site}点|转点去{site}", f"Rotate to {site}|Rotate {site}|Rotate to {site} site",
        f"{site}にローテートして", f"Перетягивайтесь на {site}", f"Tournez vers {site}", f"{site}로 돌아가")
    add(f"去{site}点|去{site}|我们去{site}点", f"Go {site}|Go to {site}|Go to {site} site",
        f"{site}に行こう", f"Идём на {site}|Идем на {site}", f"Allez en {site}", f"{site}로 가자")

PLACES = (
    ("A点|A", "A|A site|site A", "A|Aサイト", "А|A|точке А|точке A", "A", "A|에이"),
    ("B点|B", "B|B site|site B", "B|Bサイト", "Б|B|точке Б|точке B", "B", "B|비"),
    ("中路", "mid|middle|the middle", "ミッド|センター", "миду|центре", "mid", "미드"),
    ("长道|大路", "long", "ロング", "лонге", "long", "롱"),
    ("短道|小道", "short", "ショート", "шорте", "short", "숏"),
)
for places in PLACES:
    z, e, j, r, f, k = [x.split("|")[0] for x in places]
    add(f"注意{z}|小心{z}|看住{z}", f"Watch {e}", f"{j}に注意", f"Смотри {r}", f"Surveille {f}", f"{k} 조심해")
    for n in range(1, 6):
        cn = "一两三四五"[n-1]
        en = "one two three four five".split()[n-1]
        ru = "Один Двое Трое Четверо Пятеро".split()[n-1]
        fr = "Un Deux Trois Quatre Cinq".split()[n-1]
        counts = ((cn, str(n), "二" if n == 2 else cn), (en, str(n)), ("一二三四五"[n-1], str(n)),
                  (ru, str(n), "Один Два Три Четыре Пять".split()[n-1]), (fr, str(n)), ("한 두 세 네 다섯".split()[n-1], str(n)))
        templates = (
            ("{p}{n}人","{p}{n}个","{p}有{n}个","{p}有{n}个人","{p}{n}个人","{p}有{n}个敌人","{n}个敌人在{p}","{p}有{n}名敌人"),
            ("{n} at {p}","{n} {p}","{n} on {p}","{n} in {p}","{n} enemies at {p}","{n} enemy at {p}","{n} enemies on {p}","{n} enemies in {p}"),
            ("{p}に{n}人いる","{p}に{n}人","{p}{n}人","{p}に敵が{n}人いる","{p}に{n}人います"),
            ("{n} на {p}","на {p} {n}","{n} на {p} противника"),
            ("{n} en {p}","{n} sur {p}","{n} au {p}"),
            ("{p}에 {n} 명","{p} {n} 명","{p}에 {n} 명 있어"),
        )
        output = (f"{z}{cn}人", f"{en.capitalize()} at {e}" if e in ("A","B") else f"{en.capitalize()} {e}",
                  f"{j}に{n}人いる", f"{ru} на {r}", f"{fr} en {f}" if f in ("A","B") else f"{fr} au {f}", f"{k}에 {n}명")
        target = dict(zip(LANGS, output))
        for lang, variants, nums, patterns in zip(LANGS, places, counts, templates):
            for place in variants.split("|"):
                for number in nums:
                    for pattern in patterns:
                        INDEX[lang][key(pattern.format(p=place,n=number),lang)] = target


def callout(text, source, target):
    return INDEX.get(source, {}).get(key(text, source), {}).get(target)

# Common questions whose meaning can drift through the English pivot.
# Only these complete questions tolerate a missing question mark in ASR.
def question(*columns):
    output = {lang: column.split("|")[0] for lang, column in zip(LANGS, columns)}
    for lang, column in zip(LANGS, columns):
        for phrase in column.split("|"):
            base = key(phrase, lang).rstrip("?").strip()
            for suffix in ("", "?", " ?"):
                INDEX[lang][base + suffix] = output


question("你从哪里来？|你从哪儿来|你从哪来|你从哪里来的|你从哪儿来的|你是从哪里来的|你是从哪儿来的|你从哪来的",
         "Where did you come from?|Where do you come from",
         "どこから来ましたか？|あなたはどこから来ましたか|あなたはどこからきましたか|どこからきましたか|どこから来たの|どこから来たんですか|どこから来たのですか|どこから来た|どこから来ていますか|あなたはどこから来たの|どちらから来ましたか|どちらからいらっしゃいましたか",
         "Откуда ты приехал?|Откуда ты приехала|Откуда вы приехали|Откуда ты пришёл",
         "Tu viens d'où ?|D'où viens-tu|D'où venez-vous|Vous venez d'où",
         "어디에서 왔어요?|어디서 왔어요|어디서 오셨어요")
question("你是哪里人？|你是哪儿人|你是哪的人|你是哪里的人",
         "Where are you from?|Where're you from",
         "出身はどこですか？|ご出身はどちらですか|どこ出身ですか|どこの出身ですか|出身はどちらですか",
         "Ты откуда?|Откуда ты|Откуда вы", "Tu es d'où ?|Vous êtes d'où", "어디 출신이에요?")
question("你要去哪里？|你去哪|你要去哪儿|你去哪儿|你去哪里|你要去哪",
         "Where are you going?|Where are you headed",
         "どこへ行きますか？|どこに行きますか|どこに行くの|どこへ行くの|あなたはどこへ行きますか|あなたはどこに行きますか",
         "Куда ты идёшь?|Куда ты идешь", "Tu vas où ?|Où vas-tu", "어디 가요?")
question("你住在哪里？|你住哪儿|你住哪里|你住在哪儿|你住哪",
         "Where do you live?",
         "どこに住んでいますか？|あなたはどこに住んでいますか|どこに住んでるの|どこに住んでる",
         "Где ты живёшь?|Где ты живешь", "Tu habites où ?|Où habites-tu", "어디에 살아요?")
question("你从哪里弄到的？|你从哪里得到的|你从哪儿弄来的|你在哪弄到的",
         "Where did you get it?|Where did you get that",
         "どこで手に入れましたか？|どこで手に入れたの|どこで手に入れた|それはどこで手に入れましたか",
         "Где ты это взял?|Где ты это взяла", "Où as-tu trouvé ça ?", "어디서 구했어요?")
