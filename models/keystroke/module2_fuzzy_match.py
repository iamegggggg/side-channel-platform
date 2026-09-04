# ============================================================
# 語意補償 — 模組 2：模糊字典匹配 v9
#
# v9 改動（相對 v8）：
#   背景：v28 訓練資料/eval 分析發現，含生僻詞的長句子（testimony、
#   volunteered、quartet...）完全正確率遠低於一般句子，但 CNN 字元
#   準確率其實差不多（86.5% vs 88.4%）。追查後發現 match_noisy() 的
#   max_edit_distance 固定寫死 3，不管單字長度——但長詞剛好更容易累積
#   多個弱鍵（t/u/k，CNN 實測錄音辨識錯誤率 26-28%）錄音錄錯，實測
#   eval 案例裡「volunteered」被雜訊干擾後編輯距離達 4，超過固定上限，
#   整個候選詞直接被跳過，M2 完全無法修正，只能把破損字元原樣留給 M3。
#
#   1. 新增 _dynamic_max_edit_distance()：容錯上限改成隨單字長度動態
#      放寬（下限維持 3，不影響短詞行為），長詞才會放寬
#   2. 長度分桶的 tol 也一併隨單字長度放寬，理由相同——避免刪除/插入型
#      雜訊讓正確答案的長度落在候選池窗口之外
#   3. 放寬上限本身不影響既有的信心分數把關（min_confidence），
#      edit_penalty 本來就會讓距離越大的候選分數越低，這裡拿掉的只是
#      「長詞連候選都生不出來」這道多餘濾網
#
#   ⚠️ 這個修法解決不了的問題：如果雜訊把空格本身吃掉、兩個詞黏成一個
#   字串（例如 eval 裡「voljmteeredxto」），那是斷詞層級的問題，不是
#   單字拼字問題——Module 2 是逐詞比對，詞的邊界本身錯了的話，這裡的
#   修法無法處理，需要往 CNN 空格偵測或斷詞修復機制去解決。
#
# v8 改動（相對 v7）：
#   背景：v7 把字典從 10k 擴大到 40k 後，generate_data.py 產生訓練
#   資料時，Colab 執行到 medium 階段連續中斷了兩次。追查發現
#   match_noisy() 裡 length_filtered 的建構方式是對整份字典做
#   O(N) 線性掃描，字典變大 4 倍、加上訓練資料生成要呼叫這個函式
#   十幾萬次，運算量暴增到 medium/high 階段要跑很久，很可能就是
#   造成 Colab 連線不穩、逾時中斷的主因。
#
#   修法：新增 _LENGTH_BUCKETS 長度分桶索引，載入字典時依詞長分組
#   建好一次，match_noisy() 改成查表取附近長度的候選詞，
#   不用每次呼叫都掃過整份字典。
#
# v7 改動（相對 v6）：
#   背景：字典從 top10k 擴大到 top40k 後，原始 80 句測試集裡有 9 句
#   從「修正正確」退步成「修正錯誤」（例如 studies→saudis、noon→nolan、
#   new house→penthouse），根本原因是 match_noisy()（雜訊序列比對模式）
#   完全沒有常用詞加成機制，候選池變大後，新加入的低頻詞光靠字型
#   相似度就贏過原本正確的常用詞。
#
#   1. _try_load_file() 不再用 sorted(set(...)) 打散詞頻順序，
#      改為保留檔案原本按詞頻排列的順序（wordfreq 生成的字典本身就是
#      按詞頻由高到低排列）
#   2. 新增 _WORD_RANK 全域字典 + is_frequent_word()，取代原本
#      寫死的 COMMON_WORDS 小清單，改用實際詞頻排名判斷
#   3. match_noisy() 補上跟 match_wildcard() 對等的常用詞加成
#      （+0.10，排名前 10000 名視為常用），並用頻率當 confidence
#      平手時的 tie-breaker
#
# v6 改動（相對 v5）：
#   1. match_wildcard confidence 計算加入常用詞加成（+0.10）
#      使萬用字元模式和雜訊序列模式的信心尺度更一致
#   2. 放寬搜尋（tol>=1）也同樣套用常用詞加成
#
# 支援兩種輸入模式：
#   模式 A｜萬用字元  例：b_c__s_  → because
#   模式 B｜雜訊序列  例：hapby    → happy
#
# 詞表載入優先順序：
#   1. 指定外部 .txt 路徑
#   2. 同目錄自動找 top10k_words.txt / words_alpha.txt / words.txt
#   3. 首次執行自動從網路下載 top10k_words.txt
#   4. 下載失敗 → 退回內建詞表（約 1188 個詞）
#
# 需求：pip install rapidfuzz
# ============================================================

import os
import urllib.request
from rapidfuzz import process, fuzz
from rapidfuzz.distance import Levenshtein

# ----------------------------------------------------------
# 自動下載設定
# ----------------------------------------------------------
WORDLIST_URL      = "https://raw.githubusercontent.com/first20hours/google-10000-english/master/google-10000-english-no-swears.txt"
WORDLIST_FILENAME = "top10k_words.txt"

# ----------------------------------------------------------
# 內建詞表（備用，約 1188 個詞）
# ----------------------------------------------------------
BUILTIN_WORDS = sorted(set([
    # 基礎高頻詞
    "able","about","above","across","act","add","age","ago","agree","air",
    "all","allow","also","always","among","any","area","arm","around","art",
    "ask","back","bad","ball","band","bank","base","bath","bear","beat",
    "become","before","begin","bell","best","bird","black","blank","blue",
    "board","boat","body","book","both","box","boy","break","bring","brown",
    "burn","busy","came","camp","card","care","case","cash","cast","cause",
    "cell","cent","chair","change","check","city","claim","class","clean",
    "clear","close","club","coal","coat","code","cold","color","come","cook",
    "cool","corn","cost","count","cover","cross","crowd","cup","cut","dark",
    "data","date","dead","deal","dear","deep","door","down","draw","dream",
    "drink","drive","drop","drug","drum","duck","dull","dump","dust","duty",
    "each","earn","east","easy","edge","else","even","ever","exam","face",
    "fact","fail","fall","farm","fast","fate","fear","feel","feet","fell",
    "felt","field","fill","film","find","fine","fire","fish","flag","flat",
    "flew","flip","flow","foam","fold","folk","food","foot","form","fort",
    "four","free","from","fuel","full","fund","game","gave","gaze","gear",
    "gift","give","glad","glow","glue","goal","gold","good","grab","gray",
    "grew","grid","grin","grip","grow","gulf","hand","hang","hard","harm",
    "hate","have","head","heal","heap","heat","help","here","hero","hide",
    "high","hill","hint","hire","hold","hole","home","hope","horn","hour",
    "huge","hunt","hurt","idea","info","into","iron","item","just","keen",
    "keep","kick","kind","king","knot","know","lack","land","lane","last",
    "late","lead","leaf","lean","left","lend","less","life","lift","like",
    "lime","line","link","lion","list","live","load","lock","long","look",
    "loop","loss","loud","luck","made","main","make","male","mall","many",
    "mark","mass","mate","math","maze","mean","melt","menu","mind","mine",
    "mint","miss","mode","moon","more","most","much","name","near","neck",
    "need","next","nine","node","none","norm","note","noun","null","only",
    "onto","over","pace","pack","page","pain","pair","palm","park","part",
    "pass","past","path","peak","pile","pill","pipe","plan","plot","plus",
    "poem","poll","pool","poor","port","pose","post","pour","pull","pump",
    "rack","rain","rake","rank","rate","real","rely","rent","ride","ring",
    "rise","risk","road","rock","role","roll","room","root","rose","rule",
    "rush","safe","sale","same","sand","save","scan","seal","seed","seek",
    "seem","self","shed","ship","shop","shot","show","shut","side","sigh",
    "sign","silk","sing","sink","site","size","skin","skip","slow","slug",
    "snap","snow","soft","soil","sold","sole","some","song","soon","sort",
    "soul","soup","span","spin","spot","star","stay","step","stop","such",
    "suit","sure","swim","tail","talk","tall","tank","task","tell","tend",
    "tent","term","test","text","than","that","them","then","they","thin",
    "this","tide","time","tiny","tire","tone","tool","tops","torn","tour",
    "town","trap","tree","trim","trip","true","tube","tune","type","upon",
    "used","vast","veil","very","view","visa","vote","wade","wage","wall",
    "want","warn","wary","ways","week","well","went","were","west","what",
    "when","whom","wide","wild","will","wind","wire","with","word","worm",
    "wrap","yard","year","your","zero","zone",
    # 食物 / 飲料
    "apple","apricot","avocado","bacon","bagel","banana","beans","beef",
    "beer","berry","biscuit","bread","broccoli","broth","brownie","burger",
    "butter","cake","candy","carrot","cereal","cheese","cherry","chicken",
    "chips","chocolate","cider","cocoa","coffee","cola","cookie","corn",
    "cream","croissant","cucumber","curry","dessert","dinner","donut","dough",
    "drink","dumpling","egg","fish","flour","food","fruit","garlic","grape",
    "gravy","grilled","ham","honey","hotdog","ice","jam","juice","kiwi",
    "lamb","lemon","lettuce","lime","lunch","mango","meal","meat","melon",
    "milk","mint","mushroom","mustard","noodle","nuts","oats","oil","olive",
    "omelet","onion","orange","pasta","pastry","peach","pear","pepper",
    "pickle","pie","pizza","plum","pork","potato","pudding","pumpkin","ramen",
    "rice","roast","salad","salmon","salt","sauce","sausage","snack","soda",
    "soup","spinach","steak","strawberry","sugar","sushi","syrup","taco",
    "tea","toast","tomato","tuna","turkey","vanilla","vegetable","vinegar",
    "waffle","water","watermelon","wine","yogurt","zucchini",
    # 日常動作
    "answer","arrive","bake","bathe","brush","build","buy","call","carry",
    "catch","clean","climb","close","cook","cry","dance","decide","deliver",
    "draw","dream","drive","drop","eat","enjoy","enter","exercise","fall",
    "feed","feel","fight","find","finish","fix","fly","follow","forget",
    "give","grab","greet","grow","hang","hear","help","hide","hold","hug",
    "hurry","join","jump","kick","kiss","knock","laugh","learn","leave",
    "lift","listen","live","look","lose","love","make","meet","miss","move",
    "open","order","pack","paint","pay","pick","plan","play","practice",
    "prepare","pull","push","read","relax","remember","reply","rest","ride",
    "run","say","search","see","send","shop","sing","sit","sleep","smile",
    "speak","spend","stand","start","stop","study","swim","take","talk",
    "teach","tell","think","throw","travel","try","turn","understand","use",
    "wait","wake","walk","wash","watch","wave","wear","win","wish","work",
    "write","yell",
    # 家庭 / 人際
    "adult","aunt","baby","boyfriend","bride","brother","buddy","child",
    "classmate","colleague","couple","cousin","crowd","dad","daughter",
    "enemy","family","father","friend","girlfriend","grandma","grandpa",
    "group","guardian","guest","husband","infant","kid","lover","man",
    "marriage","mom","mother","neighbor","nephew","niece","parent","partner",
    "person","relative","roommate","sister","son","spouse","stranger",
    "teacher","team","uncle","wife","woman","youth",
    # 情緒 / 描述
    "afraid","aggressive","alone","amazed","angry","annoyed","anxious",
    "awful","bored","brave","bright","calm","careful","cheerful","clever",
    "comfortable","confident","confused","crazy","cute","dark","depressed",
    "disappointed","disgusted","dizzy","dull","eager","embarrassed","empty",
    "energetic","excited","exhausted","fair","faithful","famous","fantastic",
    "fearful","fine","friendly","frustrated","funny","gentle","glad","gloomy",
    "grateful","great","guilty","happy","hopeful","horrible","humble",
    "hungry","hurt","innocent","jealous","joyful","kind","lazy","lively",
    "lonely","lucky","mad","mean","miserable","moody","nervous","nice","odd",
    "optimistic","overwhelmed","patient","peaceful","pessimistic","polite",
    "proud","puzzled","quiet","relaxed","relieved","rude","sad","satisfied",
    "scared","sensitive","serious","shy","sick","silly","smart","sorry",
    "stressed","strong","stubborn","surprised","sweet","terrible","thankful",
    "thoughtful","tired","tough","troubled","unhappy","upset","warm","weak",
    "weird","wonderful","worried","young",
    # 系統 / 資安
    "access","account","admin","agent","alert","algorithm","alias","api",
    "app","archive","array","audit","auth","backup","bandwidth","binary",
    "block","boot","browser","buffer","cache","channel","cipher","client",
    "cluster","command","config","connect","container","context","control",
    "cookie","core","crash","credential","daemon","database","debug","delete",
    "deploy","detect","device","directory","disk","dns","domain","driver",
    "enable","encode","encrypt","endpoint","engine","environment","error",
    "event","exception","export","firewall","format","framework","function",
    "gateway","global","header","host","import","input","install","interface",
    "internet","kernel","layer","library","license","log","login","logout",
    "manage","memory","method","metric","module","monitor","mount","network",
    "object","package","parameter","patch","payload","plugin","pointer",
    "port","process","profile","program","project","protect","protocol",
    "proxy","queue","record","register","remote","request","resource",
    "response","router","runtime","script","secret","secure","security",
    "server","service","session","signal","socket","software","source",
    "stack","status","storage","string","subnet","switch","system","terminal",
    "thread","timeout","token","tunnel","update","upload","user","validate",
    "variable","verify","version","virtual","vulnerability","webhook",
    "workflow","password","passport","username","website","window",
    # 常用長詞
    "because","before","behind","believe","between","beyond","bought",
    "bridge","brought","button","camera","cannot","career","castle","caught",
    "center","chance","charge","choice","chosen","circle","coming","common",
    "couple","course","create","credit","damage","danger","decide","design",
    "detail","direct","doctor","dollar","during","either","enough","escape",
    "except","expect","explain","factor","figure","finger","finish","flower",
    "follow","forest","forget","formal","former","future","garden","gather",
    "gender","ground","growth","guitar","happen","health","heaven","higher",
    "honest","impact","inside","island","itself","joined","jungle","kitchen",
    "leader","leaves","letter","lights","listen","little","losing","manner",
    "market","master","matter","medium","member","middle","mirror","moment",
    "monkey","months","morning","moving","muscle","myself","nature","nearly",
    "needed","nights","nobody","normal","notice","object","office","opened",
    "option","others","output","parent","people","picked","places","planet",
    "player","pocket","police","pretty","prince","prison","problem","pulled",
    "pushed","raised","reason","recent","remain","remind","repair","repeat",
    "rescue","return","reveal","review","riding","rising","safety","school",
    "season","second","should","silver","single","skills","slowly","smooth",
    "social","soldier","solved","sounds","spaces","spring","square","stairs",
    "stands","starts","stayed","stolen","stones","stores","storms","street",
    "struck","studio","stupid","suffer","summer","sunset","taking","talked",
    "target","taught","tested","thanks","things","though","throws","ticket",
    "timing","tissue","titles","today","together","toward","travel","trying",
    "turned","twice","unable","united","unless","useful","usually","valley",
    "versus","videos","voices","wanted","waters","wealth","weight","welcome",
    "within","wonder","washed","winter","wisdom","wishes","wooden","worker",
    "worlds","worthy","writer","yellow","yourself",
    # 功能詞 / 代詞 / 高頻短詞
    "i","a","to","the","so","my","in","on","at","up","do",
    "go","be","he","me","we","it","of","or","if","by","no",
    "hi","ok","am","is","an","as","us","oh","was","are","had",
    "has","can","got","let","put","set","his","her","our","its",
    "who","all","but","not","yet","too","now","how","any","one",
    "two","ten","may","yes","way","few","for","and","you","him",
    "she","they","them","this","that","with","from","will","what",
    "your","some","more","most","been","have","than","then","when",
    "here","just","even","also","only","over","back","come","look",
    "know","find","give","live","tell","keep","feel","seem","turn",
    "show","hear","play","move","work","call","help","love","hate",
    "need","want","like","wish","hope","plan","mean","think","make",
    "take","want","into","time","well","many","such","much","very",
    "about","after","again","these","those","first","where","while",
    "could","would","should","shall","must","done","gone","seen",
    "said","made","came","took","gave","said","knew","left","read",
    "felt","kept","sent","held","lost","told","led","ran","sat",
    # 補充常用詞
    "please","birthday","feel","because","people","every","other",
    "place","world","thing","right","small","large","great","three",
    "music","always","never","maybe","already","finally","usually",
    "together","morning","evening","tonight","today","tomorrow",
    "yesterday","hello","goodbye","welcome","sorry","thank","okay",
    "school","house","money","phone","email","name","age","date",
    "monday","tuesday","wednesday","thursday","friday","saturday","sunday",
    # q,p,a,m,b 相關
    "map","amp","bam","mab","pam","spam","lamp","damp","camp","ramp",
    "clamp","stamp","champ","palm","balm","calm","psalm","mama","abba",
    "scam","tram","pram","gram","cram",
]))

# ----------------------------------------------------------
# 高頻常用詞集合
# ----------------------------------------------------------
COMMON_WORDS = set([
    "the","be","to","of","and","a","in","that","have","it","for","not",
    "on","with","he","as","you","do","at","this","but","his","by","from",
    "they","we","say","her","she","or","an","will","my","one","all","would",
    "there","their","what","so","up","out","if","about","who","get","which",
    "go","me","when","make","can","like","time","no","just","him","know",
    "take","person","into","year","your","good","some","could","them","see",
    "other","than","then","now","look","only","come","its","over","think",
    "also","back","after","use","two","how","our","work","first","well",
    "way","even","new","want","because","any","these","give","day","most",
    "us","great","between","need","large","often","hand","high","place",
    "hold","without","again","home","around","another","came","come","away",
    "happy","sad","angry","tired","hungry","bored","excited","afraid","alone",
    "love","hate","like","want","need","help","tell","ask","know","think",
    "feel","see","hear","go","come","get","make","take","give","find",
    "water","food","house","school","family","friend","mother","father",
    "brother","sister","child","baby","man","woman","boy","girl","people",
    "coffee","bread","sleep","laugh","walk","talk","read","write","play",
    "money","time","year","day","night","morning","evening","week","month",
    "happy","sorry","thank","please","hello","goodbye","yes","no","okay",
    "because","before","after","during","while","always","never","sometimes",
    "password","username","email","phone","address","name","age","date",
    "secret","protect","secure","access","account","server","network",
]) | set(BUILTIN_WORDS)

# 詞表 set（用於快速查詢，載入後由 load_word_list 填入）
_WORD_SET: set = set()

# v7 新增：詞頻排名字典（word -> rank，數字越小代表越常用）
# 用來取代寫死的 COMMON_WORDS 清單，讓 match_noisy() 也能做頻率加成。
# 排名資訊來自載入檔案的行順序（wordfreq 生成的字典本身就是按詞頻排列），
# BUILTIN_WORDS 裡沒有自然詞頻順序，一律排在最後（rank 很大，等於不給加成）。
_WORD_RANK: dict = {}

# v7 新增：頻率加成參數
#   FREQ_BONUS_RANK_CUTOFF：排名在這個數字以內視為「夠常用」，給加成
#   FREQ_BONUS_VALUE：加成大小，跟 match_wildcard() 原本的 COMMON_WORDS +0.10 對齊
FREQ_BONUS_RANK_CUTOFF = 10000
FREQ_BONUS_VALUE = 0.10

# v8 新增：長度分桶索引（word_list 依長度預先分組），取代 match_noisy()
# 裡每次呼叫都要對整份字典做 O(N) 線性掃描的寫法。
# 背景：字典從 10k 擴大到 40k 後，generate_data.py 產生訓練資料時
# match_noisy() 被呼叫十幾萬次，每次都線性掃描 3.8 萬個詞，
# 造成 Colab 執行時間暴增、疑似因此觸發連線中斷。
_LENGTH_BUCKETS: dict = {}


def _build_length_buckets(word_list: list):
    """依詞長分桶，match_noisy() 只需查表取出附近長度的詞，
    不用每次都掃過整份字典"""
    global _LENGTH_BUCKETS
    buckets: dict = {}
    for w in word_list:
        buckets.setdefault(len(w), []).append(w)
    _LENGTH_BUCKETS = buckets


def _get_length_filtered(query_len: int, tol: int) -> list:
    """從長度分桶索引取出候選詞，等價於原本的
    [w for w in word_list if abs(len(w)-query_len)<=tol]，但不用線性掃描"""
    result = []
    for length in range(query_len - tol, query_len + tol + 1):
        result.extend(_LENGTH_BUCKETS.get(length, []))
    return result


def _build_word_rank(ordered_words: list, extra_words: list = None):
    """依載入順序建立 rank 字典；extra_words（例如 BUILTIN_WORDS）沒有自然順序，
    排在 ordered_words 之後，不給頻率加成"""
    global _WORD_RANK
    rank = {}
    for i, w in enumerate(ordered_words):
        if w not in rank:
            rank[w] = i
    if extra_words:
        offset = len(ordered_words)
        for i, w in enumerate(extra_words):
            if w not in rank:
                rank[w] = offset + i
    _WORD_RANK = rank


def is_frequent_word(word: str) -> bool:
    """v7 新增：取代寫死的 COMMON_WORDS 判斷，改用實際詞頻排名"""
    return _WORD_RANK.get(word, float("inf")) < FREQ_BONUS_RANK_CUTOFF


# ----------------------------------------------------------
# 詞表載入
# ----------------------------------------------------------

def _try_load_file(filepath: str) -> list | None:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            # v7 修正：保留檔案原本的詞頻順序（例如 wordfreq 生成的 top40k_words.txt
            # 是按詞頻由高到低排列的），不再用 sorted() 打散成字母順序。
            # 這個順序後續會拿來當作 match_noisy() 頻率加成的依據。
            seen = set()
            words = []
            for line in f:
                w = line.strip().lower()
                if w and w.isalpha() and w not in seen:
                    seen.add(w)
                    words.append(w)
        return words
    except FileNotFoundError:
        return None


def _auto_download(save_path: str) -> bool:
    print(f"[詞表] 嘗試自動下載 {WORDLIST_URL} ...")
    try:
        urllib.request.urlretrieve(WORDLIST_URL, save_path)
        print(f"[詞表] 下載完成，已儲存至 {save_path}")
        return True
    except Exception as e:
        print(f"[詞表] 下載失敗：{e}")
        return False


def load_word_list(filepath: str = None) -> list:
    global _WORD_SET
    script_dir = os.path.dirname(os.path.abspath(__file__))

    if filepath:
        words = _try_load_file(filepath)
        if words:
            print(f"[詞表] 外部檔案 {filepath}，共 {len(words)} 個單字")
            _WORD_SET = set(words)
            _build_word_rank(words, BUILTIN_WORDS)
            _build_length_buckets(words)
            print(f"[詞表] 已建立長度分桶索引（{len(_LENGTH_BUCKETS)} 個長度區間），"
                  f"match_noisy() 不用再線性掃描整份字典")
            return words
        print(f"[詞表] 找不到 {filepath}，繼續往下找")

    default_path = os.path.join(script_dir, WORDLIST_FILENAME)
    words = _try_load_file(default_path)
    if words:
        # v7 修正：merged 不再用 sorted(set(...))（會打散詞頻順序），
        # 改成保留 words 的原始順序在前，BUILTIN_WORDS 裡沒出現過的詞附加在後面
        extra = [w for w in BUILTIN_WORDS if w not in set(words)]
        merged = words + extra
        print(f"[詞表] 找到 {WORDLIST_FILENAME}，共 {len(merged)} 個單字（含內建詞彙）")
        _WORD_SET = set(merged)
        _build_word_rank(words, BUILTIN_WORDS)
        _build_length_buckets(merged)
        print(f"[詞表] 已建立長度分桶索引（{len(_LENGTH_BUCKETS)} 個長度區間），"
              f"match_noisy() 不用再線性掃描整份字典")
        return merged

    alt_path = os.path.join(script_dir, "words.txt")
    words = _try_load_file(alt_path)
    if words:
        print(f"[詞表] 找到 words.txt，共 {len(words)} 個單字")
        _WORD_SET = set(words)
        _build_word_rank(words, BUILTIN_WORDS)
        _build_length_buckets(words)
        return words

    if _auto_download(default_path):
        words = _try_load_file(default_path)
        if words:
            extra = [w for w in BUILTIN_WORDS if w not in set(words)]
            merged = words + extra
            print(f"[詞表] 使用下載詞表 + 內建詞表，共 {len(merged)} 個單字")
            _WORD_SET = set(merged)
            _build_word_rank(words, BUILTIN_WORDS)
            _build_length_buckets(merged)
            return merged

    print(f"[詞表] 使用內建詞表（備用），共 {len(BUILTIN_WORDS)} 個單字")
    _WORD_SET = set(BUILTIN_WORDS)
    _build_word_rank(BUILTIN_WORDS)
    _build_length_buckets(BUILTIN_WORDS)
    return BUILTIN_WORDS


# ----------------------------------------------------------
# 模式 A：萬用字元匹配（v6 改進：加入常用詞加成）
# ----------------------------------------------------------

def _wildcard_match(pattern: str, word: str) -> bool:
    if len(pattern) != len(word):
        return False
    for p_ch, w_ch in zip(pattern, word):
        if p_ch != "_" and p_ch != w_ch:
            return False
    return True


def match_wildcard(pattern: str, word_list: list, top_n: int = 5, verbose: bool = True) -> list:
    pattern = pattern.lower()
    known_count = sum(1 for c in pattern if c != "_")
    total = len(pattern)

    def _search(wlist, tol=0):
        seen = set()
        results = []
        for word in wlist:
            if word in seen:
                continue
            if tol == 0:
                if _wildcard_match(pattern, word):
                    seen.add(word)
                    base_conf = known_count / total
                    # ✅ v6: 常用詞加成 +0.10
                    freq_bonus = 0.10 if word in COMMON_WORDS else 0.0
                    confidence = round(min(base_conf + freq_bonus, 1.0), 4)
                    results.append({
                        "word": word, "mode": "wildcard",
                        "known_ratio": f"{known_count}/{total}",
                        "blanks": total - known_count,
                        "confidence": confidence,
                    })
            else:
                if abs(len(word) - total) > tol:
                    continue
                min_len = min(len(pattern), len(word))
                match_count = sum(
                    1 for i in range(min_len)
                    if pattern[i] != "_" and pattern[i] == word[i]
                )
                if known_count > 0 and match_count == known_count:
                    seen.add(word)
                    base_conf = (known_count / total) * 0.8
                    # ✅ v6: 放寬搜尋也套用常用詞加成
                    freq_bonus = 0.10 if word in COMMON_WORDS else 0.0
                    confidence = round(min(base_conf + freq_bonus, 1.0), 4)
                    results.append({
                        "word": word, "mode": "wildcard",
                        "known_ratio": f"{known_count}/{total}",
                        "blanks": total - known_count,
                        "confidence": confidence,
                    })
        results.sort(key=lambda x: (x["confidence"], x["word"] in COMMON_WORDS), reverse=True)
        return results[:top_n]

    results = _search(word_list, tol=0)
    if not results:
        results = _search(word_list, tol=1)
        if results and verbose:
            print("  [提示] 已放寬 ±1 字母搜尋")
    if not results:
        results = _search(word_list, tol=2)
        if results and verbose:
            print("  [提示] 已放寬 ±2 字母搜尋")
    if not results:
        results = _search(word_list, tol=3)
        if results and verbose:
            print("  [提示] 已放寬 ±3 字母搜尋")
    if not results:
        known_letters = "".join(c for c in pattern if c != "_")
        if known_letters:
            if verbose:
                print(f"  [提示] 長度無法匹配，改用已知字母 '{known_letters}' 做模糊搜尋")
            fallback = match_noisy(known_letters, word_list, top_n=5, score_cutoff=50.0, max_edit_distance=4)
            for r in fallback:
                r["mode"] = "wildcard_fallback"
            results = fallback
    return results


# ----------------------------------------------------------
# 模式 B：雜訊序列匹配
# ----------------------------------------------------------

MIN_CONFIDENCE = 0.45

SHORT_WORD_WHITELIST = set([
    "a","i","o",
    "an","as","at","be","by","do","go","he","hi","if","in","is","it",
    "me","my","no","of","oh","ok","on","or","so","to","up","us","we",
    "am","ax","ad","ah","ai","am","aw","ay",
    "do","go","he","hi","ho","id","in","is","it","mm","no","oh","ok",
])


# ============================================================
#   v9 修補：max_edit_distance 改成隨單字長度動態調整
#
#   背景：原本 max_edit_distance 固定是 3，不管單字 4 個字母還是 11 個
#   字母都一樣。但 CONFUSION 矩陣顯示 t/u/k 是目前真正的弱鍵（辨識錯誤率
#   26-28%），單字越長、含這些弱鍵字母的機率越高，累積 2-3 個以上錄音
#   錯誤字元的機率也越高——長詞、生僻詞（testimony、volunteered、
#   quartet...）恰好最常踩到這條線。實測 eval 結果裡「volunteered」被
#   雜訊干擾後跟正解編輯距離達 4，超過固定上限，整個候選詞被 continue
#   跳過，等於連被考慮的機會都沒有，M2 只能原樣留著破損字元交給 M3。
#
#   修法：改成「至少 3，但長單字可以更寬」，寬多少用單字長度算，不是
#   寫死一個數字。放寬上限本身不會讓亂猜的候選通過——confidence 計算
#   裡的 edit_penalty 本來就會讓距離越大的候選分數越低，真正把關的還是
#   min_confidence，這個硬上限原本只是「讓長詞連候選都生不出來」的
#   多餘濾網，拿掉／放寬並不會降低既有的信心分數把關機制。
# ============================================================
def _dynamic_max_edit_distance(query_len: int, base: int = 3) -> int:
    """單字越長，容許的編輯距離上限越寬，取跟原本 base 值的較大者，
    確保短詞維持原本行為（base=3 時，4~7 個字母的詞上限仍是 3），
    只有長詞才會被放寬。"""
    return max(base, round(query_len * 0.4))


def match_noisy(
    key_sequence,
    word_list: list,
    top_n: int = 5,
    score_cutoff: float = 45.0,
    max_edit_distance: int = 3,
    min_confidence: float = MIN_CONFIDENCE,
) -> list:
    query = "".join(key_sequence).lower() if isinstance(key_sequence, list) else key_sequence.lower()
    query_len = len(query)

    word_list_set = _WORD_SET if _WORD_SET else set(word_list)
    if query in word_list_set:
        return [{"word": query, "mode": "noisy", "fuzzy_score": 100.0,
                 "edit_distance": 0, "confidence": 1.0}]

    if query_len <= 2:
        candidates_2 = [w for w in SHORT_WORD_WHITELIST
                        if abs(len(w) - query_len) <= 1 and w in word_list_set]
        if not candidates_2:
            return []
        raw = process.extract(query, candidates_2, scorer=fuzz.WRatio,
                               limit=top_n, score_cutoff=50.0)
        results = []
        for word, score, _ in raw:
            edit_dist = Levenshtein.distance(query, word)
            edit_penalty = max(0.0, 1.0 - edit_dist / max(query_len, len(word)))
            confidence = round((score / 100) * 0.6 + edit_penalty * 0.4, 4)
            if confidence >= min_confidence:
                results.append({"word": word, "mode": "noisy",
                                 "fuzzy_score": round(score, 1),
                                 "edit_distance": edit_dist,
                                 "confidence": confidence})
        results.sort(key=lambda x: x["confidence"], reverse=True)
        return results[:top_n]

    short_word = query_len <= 4
    # v9：tol（長度分桶容許的長度差）也隨單字長度放寬一點，理由跟
    # max_edit_distance 一樣——長詞如果被刪除/插入型雜訊影響，長度差
    # 也可能超過原本固定的 2，導致正確答案根本不在候選池裡，
    # 連 edit_distance 檢查都輪不到。短詞（<=4）維持原本的 1 不變。
    tol = 1 if query_len <= 3 else (1 if short_word else max(2, round(query_len * 0.2)))
    # v8 修正：改用長度分桶索引查表，不再對整份字典（可能上萬詞）做線性掃描
    if _LENGTH_BUCKETS:
        length_filtered = _get_length_filtered(query_len, tol)
    else:
        length_filtered = [w for w in word_list if abs(len(w) - query_len) <= tol]

    raw_results = process.extract(
        query, length_filtered,
        scorer=fuzz.WRatio,
        limit=top_n * 3,
        score_cutoff=score_cutoff,
    )

    seen = set()
    candidates = []
    for word, score, _ in raw_results:
        if word in seen:
            continue
        edit_dist = Levenshtein.distance(query, word)
        # v9：動態上限用 query 跟候選詞兩者取長的那個來算——如果只用
        # query_len，遇到雜訊剛好刪字的情況，query_len 會比正確答案短，
        # 算出來的上限反而更嚴，跟原意相反。
        effective_max_edit_distance = _dynamic_max_edit_distance(
            max(query_len, len(word)), base=max_edit_distance
        )
        if edit_dist > effective_max_edit_distance:
            continue

        if query_len <= 4 and word not in word_list_set:
            continue

        seen.add(word)
        edit_penalty = max(0.0, 1.0 - edit_dist / max(query_len, len(word)))
        base_confidence = (score / 100) * 0.6 + edit_penalty * 0.4

        # v7 修正：字典擴大後（例如 top10k → top40k），新加入的低頻詞
        # 純靠字型相似度就可能打敗原本正確的常用詞（例如 studies vs saudis、
        # noon vs nolan）。這裡比照 match_wildcard() 原本就有的常用詞加成，
        # 給頻率排名在前 FREQ_BONUS_RANK_CUTOFF 名以內的詞加分，
        # 讓候選池變大時，常用詞在信心分數相近時仍然優先。
        freq_bonus = FREQ_BONUS_VALUE if is_frequent_word(word) else 0.0
        confidence = round(min(base_confidence + freq_bonus, 1.0), 4)

        if confidence < min_confidence:
            continue

        candidates.append({
            "word": word, "mode": "noisy",
            "fuzzy_score": round(score, 1),
            "edit_distance": edit_dist,
            "confidence": confidence,
            "is_frequent": is_frequent_word(word),
        })

    # v7 修正：confidence 平手（或極接近）時，優先選常用詞
    candidates.sort(key=lambda x: (x["confidence"], x["is_frequent"]), reverse=True)
    return candidates[:top_n]


# ----------------------------------------------------------
# 統一入口
# ----------------------------------------------------------

def fuzzy_match(
    query,
    word_list: list,
    top_n: int = 5,
    min_confidence: float = MIN_CONFIDENCE,
    verbose: bool = True,
    **kwargs
) -> list:
    if isinstance(query, str) and "_" in query:
        results = match_wildcard(query, word_list, top_n=top_n, verbose=verbose)
    else:
        results = match_noisy(query, word_list, top_n=top_n,
                              min_confidence=min_confidence, **kwargs)

    return [r for r in results if r.get("confidence", 0) >= min_confidence]


# ----------------------------------------------------------
# 格式化輸出
# ----------------------------------------------------------

def print_results(query, results: list):
    q_str = "".join(query) if isinstance(query, list) else query
    mode = results[0]["mode"] if results else "?"
    mode_label = "萬用字元" if mode == "wildcard" else "雜訊序列"
    print(f"\n  輸入：{repr(q_str)}   [{mode_label}]")
    print(f"  {'排名':<4} {'候選詞':<18} {'信心':>6}   {'詳細'}")
    print("  " + "-" * 56)
    for i, c in enumerate(results, 1):
        bar = "█" * int(c["confidence"] * 10)
        if mode == "wildcard":
            detail = f"已知 {c['known_ratio']}，空格 {c['blanks']} 個"
        else:
            detail = f"相似度 {c['fuzzy_score']}  編輯距離 {c['edit_distance']}"
        print(f"  #{i:<3} {c['word']:<18} {c['confidence']:>6.4f}   {bar}  {detail}")
    if not results:
        print("  （無符合候選詞）")


# ----------------------------------------------------------
# 主程式測試
# ----------------------------------------------------------

if __name__ == "__main__":
    word_list = load_word_list()

    print("\n" + "=" * 60)
    print("  快速測試")
    print("=" * 60)

    tests = [
        "b_c__s_",    # because
        "h_ppy",      # happy
        "pas_wo_d",   # password
        "s_r_wb_rry", # strawberry
        "hapby",      # happy（雜訊）
        "passwqrd",   # password（雜訊）
        "_at",        # cat/hat/bat
        "wmt",        # 應回傳空或合理詞
        "qt",         # 應回傳空
        "emtr",       # 應回傳空或合理詞
    ]
    expected = ["because","happy","password","strawberry","happy","password",
                "cat","want","to","enter"]

    for q, exp in zip(tests, expected):
        r = fuzzy_match(q, word_list, top_n=3)
        top = r[0]["word"] if r else "（無）"
        mark = "✓" if top == exp else "~"
        conf = f"  conf={r[0]['confidence']:.2f}" if r else ""
        print(f"  {mark} {repr(q):<16} → {top:<12}{conf}  (期望: {exp})")
