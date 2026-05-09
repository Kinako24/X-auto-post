import random
import re
import datetime
import time
import json
from playwright.sync_api import sync_playwright

# 特定の美容関連キーワード
beauty_keywords = [
        "毛穴", "脂性肌", "乾燥", "スキンケア", "化粧水", "美容液", "クリーム",
        "ピーリング", "肌", "肌荒れ", "テカリ", "皮脂", "保湿", "肌荒れ",
        "ターンオーバー", "クレンジング", "韓国美容", "コスメ", "成分",
        "弾力", "ハリ", "たるみ", "シワ", "美白", "トーンアップ",
        "セラミド", "ヒアルロン酸", "ビタミン", "レチノール", "ナイアシン",
        "ティントリートメント", "シートマスク", "エッセンス", "浮腫み", "むくみ" ,"インナードライ", "PDRN", "NMN"
    ]

TWEET_TEMPLATES = [
    "私も脂性肌で毛穴が気になってるけど、実は乾燥が原因ってケースが多いんだよね。脂性肌だからって保湿を控えちゃうのはNG。肌が乾燥すると皮脂って過剰分泌されちゃって、毛穴が開きやすくなるんだ。夜のスキンケアで保湿成分をしっかり補給するだけで変わるよ。",
    "韓国美容の『層構造』ってほんと効果的。化粧水でしっかり水分補給してから美容液で有効成分を浸透させて、最後に軽めのクリームで保護する。この順序を守るだけで脂性肌でもテカリを防げるよ。私も試してみて、いい感じ。",
    "毛穴悩みって20代から出やすいけど、それって肌のターンオーバーが乱れやすくなるから。定期的にピーリングとかするより、日常の正しいクレンジングと保湿の方がよっぽど効果的。これ、美容の基本中の基本だよね。",
    "朝と夜でスキンケアを使い分けるって、すごく大切。朝は皮脂バランスを整える軽めのテクスチャーを選んで、夜は肌の修復を促進する栄養価の高い美容液をセレクト。この使い分けだけで効果って大きく変わるよ。試してみて。",
    "毛穴が目立つ＝皮脂が多いって思ってる人多いけど、実はたるみが関係してるケースも多い。30代になると肌の弾力が低下して毛穴が開いて見えちゃう。だからコラーゲンとかエラスチンケアも大事になってくるんだ。複合的なケアが必要だよね。",
    "韓国コスメが流行る理由、知ってる。シンプルな成分構成と高い効果性なんだよね。不要な添加物を最小限に抑えて、肌が本当に必要な成分に特化してるから。脂性肌こそこのアプローチが合うんだ。実際に効果出やすいので、試してみて。"
]

def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def is_japanese(text):
    return re.search(r'[ぁ-んァ-ン一-龥]', text) is not None

def is_logged_in(page):
    """ログイン状態を確認（安定版）"""
    try:
        page.goto("https://x.com/home", wait_until="domcontentloaded")
        page.wait_for_timeout(5000)

        print("URL:", page.url)
        print("TITLE:", page.title())

        # ① URLで判定
        if "login" in page.url or "i/flow" in page.url:
            return False

        # ② 軽い要素で判定
        try:
            page.wait_for_selector('a[href="/compose/post"]', timeout=10000)
            return True
        except:
            pass

        # ③ フォールバック（ナビがあればOK）
        nav_exists = page.locator("nav[role='navigation']").count() > 0

        return nav_exists

    except Exception as e:
        print(f"ログイン状態チェックエラー: {e}")
        return False

def fetch_trending_topics(page):
    """トレンドトピックを取得（安定版）"""
    print("=== トレンド取得開始 ===")

    # ① exploreへ
    page.goto("https://x.com/home")
    page.wait_for_timeout(3000)
    page.goto("https://x.com/explore/tabs/for_you")
    print("遷移後URL:", page.url)

    # ② しっかり待つ
    page.wait_for_timeout(8000)

    # ③ スクロールで読み込み
    page.mouse.wheel(0, 2000)
    page.wait_for_timeout(3000)

    topics = []

    # ④ trend要素取得
    trend_items = page.locator('[data-testid="trend"]')
    count = trend_items.count()
    print("trend要素数:", count)
    print(trend_items.all_inner_texts()[:10])  # デバッグ用に最初の数件を表示

    # ⑤ fallback（trend取れない場合）
    if count == 0:
        print("trend取れず → fallback発動")
        alt_items = page.locator("div[dir='ltr']")
        count = alt_items.count()

        for i in range(min(count, 20)):
            try:
                text = normalize_text(alt_items.nth(i).inner_text())
                if len(text) > 5:
                    topics.append(text)
            except:
                continue

        return topics[:10]

    # ⑥ 通常ルート
    for i in range(min(count, 10)):
        try:
            text = trend_items.nth(i).inner_text()
            topics.append(normalize_text(text))
        except:
            continue

    return topics

def filter_beauty_trends(topics):
    """トレンドから美容関連のものをフィルタリング"""
    beauty_topics = []
    for topic in topics:
        lower_topic = topic.lower()
        if any(keyword.lower() in lower_topic for keyword in beauty_keywords):
            beauty_topics.append(topic)
    return beauty_topics if beauty_topics else topics[:1]

def fetch_popular_tweets(page):
    """人気ツイート取得（完全安定版）"""
    print("=== 人気ツイート取得開始 ===")

    page.goto("https://x.com/home", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)

    if "i/flow/login" in page.url:
        return False

    all_tweets = []
    seen_texts = set()
    prev_count = 0

    for _ in range(5):

        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(2500)

        tweets = page.locator("article")
        count = tweets.count()

        if count == 0:
            page.wait_for_timeout(2000)
            continue

        for i in range(count):
            try:
                tweet = tweets.nth(i)

                texts = tweet.locator("div[lang]").all_inner_texts()
                text = normalize_text(" ".join(texts))

                if text in seen_texts:
                    continue

                seen_texts.add(text)
                all_tweets.append((text, tweet))

            except Exception as e:
                print("DEBUG ERROR:", e)
                continue

        if count == prev_count:
            break

        prev_count = count

    popular_tweets = []

    for tweet_text, tweet in all_tweets:
        try:
            lower_text = tweet_text.lower()

            if any(word in lower_text for word in ["広告", "pr", "プロモーション", "ad", "sponsored"]):
                continue

            if not is_japanese(tweet_text):
                continue

            if not any(k.lower() in lower_text for k in beauty_keywords):
                continue

            # like取得
            like_count = 0

            try:
                like_button = tweet.locator('[data-testid="like"]').first

                like_text = like_button.inner_text().strip()

                print("LIKE RAW:", repr(like_text))

                if like_text:

                    like_text = like_text.replace(",", "").upper()

                    if "万" in like_text:
                        num = re.search(r'([\d.]+)', like_text)
                        if num:
                            like_count = int(float(num.group(1)) * 10000)

                    elif "K" in like_text:
                        num = re.search(r'([\d.]+)', like_text)
                        if num:
                            like_count = int(float(num.group(1)) * 1000)

                    else:
                        num = re.search(r'(\d+)', like_text)
                        if num:
                            like_count = int(num.group(1))

            except Exception as e:
                print("LIKE取得失敗:", e)

            print("LIKE DEBUG:", like_count)

            if like_count >= 20:
                popular_tweets.append((tweet_text, tweet))

        except Exception as e:
            print("ERROR:", e)
            continue

    print(f"取得ツイート数: {len(popular_tweets)}")
    return popular_tweets

def extract_keywords_from_tweet(text: str) -> list:
    """ツイートから主要なキーワードを抽出"""
    keywords = [] 
    
    for keyword in beauty_keywords:
        if keyword in text:
            keywords.append(keyword) 
    return keywords

def analyze_tweet_content(tweet_text: str) -> dict:
    """ツイートの内容を分析して特徴を抽出"""
    analysis = {
        "keywords": extract_keywords_from_tweet(tweet_text),
        "has_problem": any(w in tweet_text for w in ["悩み", "問題", "困る", "困ってる", "困ってた", "悩んでる"]),
        "has_solution": any(w in tweet_text for w in ["効果", "試した", "改善", "変わった", "おすすめ", "推奨"]),
        "has_comparison": any(w in tweet_text for w in ["より", "〜より", "〜方が", "〜ほうが", "VS"]),
        "has_personal_experience": any(w in tweet_text for w in ["私", "俺", "自分", "個人的", "実際"]),
    }   
    return analysis

def generate_original_tweet(popular_tweets: list, trends: list) -> str:
    """分析したツイートとトレンドから新しい文章を生成"""
    if not popular_tweets:
        return None
    
    # 複数のツイートから情報を抽出
    all_keywords = set()
    problem_patterns = []
    solution_patterns = []
    
    for tweet_text, _ in popular_tweets[:8]:  # 上位8件を分析
        analysis = analyze_tweet_content(tweet_text)
        all_keywords.update(analysis["keywords"])
        
        # 問題と解決方法のパターンを抽出
        if analysis["has_problem"]:
            problem_patterns.append(tweet_text)
        if analysis["has_solution"]:
            solution_patterns.append(tweet_text)
    
    # ベースキーワード
    keywords_list = list(all_keywords)[:3]
    base_topic = keywords_list[0] if keywords_list else "美容"
    
    # 文章生成パターン
    generation_patterns = [
        # パターン1: 一般的な知識 + 理由 + 結論
        lambda: f"{base_topic}について、{random.choice(['実は', 'よく知られてるけど', '意外と'])}{random.choice(['重要', '大事', '基本'])}なのって{random.choice(['バリア機能', 'ターンオーバー', '保湿力', '肌質改善'])}なんだよね。これ理解してるだけで対策って全然違ってくる。",
        
        # パターン2: 疑問形 + 解説 + 推奨
        lambda: f"{base_topic}でよく見かけるけど、{random.choice(['なぜ？', '知ってる？', '理由は？'])}{random.choice(['簡単', 'シンプル'])}{random.choice(['なケア', 'な方法'])}ほど効果出やすいんだ。複雑にするより基本を徹底する方が重要。",
        
        # パターン3: 対比 + 推奨
        lambda: f"{base_topic}、{random.choice(['高級コスメより', 'テクより', '成分より'])}実は{random.choice(['使い方', '順序', '回数', 'タイミング'])}の方が効果大きい。シンプルなルーティンを毎日続ける方が、高いコスメより結果出るよ。",
        
        # パターン4: 段階的なアドバイス
        lambda: f"{base_topic}の効果を高めるなら、ステップが大事。まずは{random.choice(['クレンジング', '保湿', '栄養補給'])}から始めて、その次に{random.choice(['美容液', 'マスク', 'クリーム'])}を加える。段階的にケアを整えるのがコツだよ。",
        
        # パターン5: 時間軸での効果説明
        lambda: f"{base_topic}、結果が出始めるのって大体{random.choice(['2週間', '1ヶ月', '2ヶ月'])}から。短期的には変化分からないけど、継続してるとマジで変わる。即効性より持続力を意識すること大事。",
    ]
    
    generated = random.choice(generation_patterns)()
    
    return generated

def retweet_tweet(page, tweet_element):
    """ツイートをリツイート"""
    try:
        rt_button = tweet_element.locator('[data-testid="retweet"]').first
        rt_button.click()
        page.wait_for_timeout(1000)
        # 確認ボタン
        confirm_button = page.locator('[data-testid="retweetConfirm"]').first
        if confirm_button.is_visible():
            confirm_button.click()
        page.wait_for_timeout(2000)
        print("✓ RT完了")
    except Exception as e:
        print(f"✗ RTエラー: {e}")

def reply_to_tweet(page, tweet_element, reply_text: str):
    """ツイートにリプライ"""
    try:
        print("リプライ開始")

        # リプライボタン
        reply_button = tweet_element.locator('[data-testid="reply"]').first
        reply_button.click()

        # モーダル待機
        page.wait_for_selector('div[role="textbox"]:visible', timeout=15000)

        # visible textboxのみ取得
        text_area = page.locator('div[role="textbox"]:visible').last
        text_area.click()

        page.wait_for_timeout(1000)

        # 入力
        text_area.press_sequentially(reply_text, delay=40)
        page.wait_for_timeout(3000)
        actual_text = text_area.inner_text()

        print("入力確認:", actual_text)
        print("文字数:", len(actual_text))

        # リプライボタンdisabled確認
        reply_submit = page.locator('[data-testid="tweetButton"]:visible').last
        disabled = reply_submit.get_attribute("aria-disabled")
        print("ボタン状態:", disabled)

        # 有効化待機
        page.wait_for_function("""
        () => {
            const buttons = document.querySelectorAll('[data-testid="tweetButton"]');
            const btn = buttons[buttons.length - 1];
            return btn && btn.getAttribute('aria-disabled') !== 'true';
        }
        """, timeout=15000)

        print("リプライボタン有効")

        # 投稿
        reply_submit.click()
        page.wait_for_timeout(3000)

        print("✓ リプライ完了")

    except Exception as e:
        print(f"✗ リプライエラー: {e}")
        print("現在URL:", page.url)

def build_reply(tweet_text: str) -> str:
    """リプライ用テキストを生成"""
    template = random.choice(TWEET_TEMPLATES)
    return template[:100] + " #美容"

def extract_core_topic(text: str):
    text = re.sub(r"Promoted.*", "", text)
    text = re.sub(r"タップで.*", "", text)
    text = re.sub(r"新商品.*", "", text)
    text = re.sub(r"キャンペーン.*", "", text)

    keywords = ["美容液ファンデ", "ファンデ", "毛穴", "韓国コスメ", "スキンケア"]

    for k in keywords:
        if k in text:
            return k

    # 最終保険：最初の数文字だけ
    return text.split()[0]

def build_buzz_tweet(page):
    # --- トレンド取得 ---
    try:
        trends = fetch_trending_topics(page)
        beauty_trends = filter_beauty_trends(trends)
    except Exception as e:
        print("トレンド取得失敗:", e)
        beauty_trends = []

    # --- 人気ツイート取得 ---
    try:
        popular_tweets = fetch_popular_tweets(page)
    except Exception as e:
        print("人気ツイート取得失敗:", e)
        popular_tweets = []

    # デバッグ
    print("人気ツイート数:", len(popular_tweets))
    print("美容トレンド数:", len(beauty_trends))

    # ① 人気ツイート
    if popular_tweets:
        return generate_original_tweet(popular_tweets, trends)

    # ② トレンドベース（ここが改善ポイント）
    if beauty_trends:
        raw_topic = random.choice(beauty_trends)
        topic = extract_core_topic(raw_topic)
        topic_variants = [topic] + extract_keywords_from_tweet(raw_topic)
        topic = random.choice(topic_variants)

        templates = [
            f"{topic}って話題だけど、実はスキンケアの基本がかなり重要。"
            f"{topic}見て思うけど、結局いちばん効くのは土台ケア。",
            f"{topic}系は流行りに見えるけど、本質はかなりシンプル。",
            f"{topic}って派手に見えるけど、やることは単純。",
            f"{topic}って結局習慣なんだよね。",
        ]
        return random.choice(templates)

    # ③ fallback（完全ランダム）
    topic = random.choice(beauty_keywords)

    templates = [
        f"{topic}は実は“やり方”より“順番”が重要。",
        f"{topic}って意識するだけで肌の安定感かなり変わる。",
        f"{topic}は結局ベースケアが9割。",
    ]
    return random.choice(templates)


def post_tweet(page, text: str):
    try:
        print("投稿開始")

        # ① ホームへ
        page.goto("https://x.com/home", wait_until="domcontentloaded")
        page.wait_for_timeout(5000)

        # モーダル開く
        open_btn = page.locator('[data-testid="SideNav_NewTweet_Button"]')
        open_btn.click()

        # ② 入力欄待機
        textbox = page.locator('div[data-testid="tweetTextarea_0"]').first
        textbox.wait_for(state="visible", timeout=15000)

        print("入力欄OK")

        textbox.click()
        textbox.fill(text)
        page.wait_for_timeout(1000)
        textbox.press("End")
        page.keyboard.type(" ", delay=50)
        page.keyboard.press("Backspace")
        page.wait_for_timeout(3000)

        # 投稿ボタン探す
        buttons = page.locator('[data-testid="tweetButton"], [data-testid="tweetButtonInline"]')
        count = buttons.count()
        clicked = False

        # 最大10秒待つ
        for _ in range(20):

            for i in range(count):
                btn = buttons.nth(i)

                try:
                    visible = btn.is_visible()
                    disabled = btn.get_attribute("aria-disabled")
                    print(i, visible, disabled, btn.inner_text())

                    if visible and disabled != "true":
                        btn.click()
                        print("✓ 投稿完了")

                        clicked = True
                        break

                except Exception as e:
                    print("BUTTON ERROR:", e)

            if clicked:
                break

            page.wait_for_timeout(500)

        if not clicked:
            raise Exception("有効な投稿ボタンなし")

        page.wait_for_timeout(5000)

    except Exception as e:
        print(f"✗ エラー: {e}")
        raise

def main():
    print("=" * 60)
    print("X自動投稿スクリプト")
    print("=" * 60)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, channel="chrome")
        context = browser.new_context()
        
        with open("cookies_playwright.json", "r", encoding="utf-8") as f:
            cookies = json.load(f)

        context.add_cookies(cookies)

        page = context.new_page()
        page.goto("https://x.com/home")
        page.wait_for_timeout(5000)

        print("ログイン済み状態で起動成功")

        #browser.close()

        # ⑤ 自動投稿ループ
        daily_counts = {'posts': {'morning': 0, 'noon': 0, 'evening': 0}, 'rt': 0}
        morning_limit = random.randint(2, 4)
        last_date = datetime.date.today()

        while True:
            now = datetime.datetime.now()
            current_date = now.date()

            # 日付リセット
            if current_date != last_date:
                daily_counts = {'posts': {'morning': 0, 'noon': 0, 'evening': 0}, 'rt': 0}
                morning_limit = random.randint(2, 4)
                last_date = current_date
                print(f"\n📅 新しい日付: {current_date}")

            hour = now.hour
            action = None

            post_condition = (
                (7 <= hour < 11 and daily_counts['posts']['morning'] < morning_limit) or
                (11 <= hour < 15 and daily_counts['posts']['noon'] < 2) or
                (18 <= hour < 22 and daily_counts['posts']['evening'] < 4) or
                (
                    7 <= hour < 23 and
                    (
                        daily_counts['posts']['morning'] +
                        daily_counts['posts']['noon'] +
                        daily_counts['posts']['evening']
                    ) < 3
                )
            )

            if post_condition:
                action = 'post'

                if 9 <= hour < 11 and daily_counts['rt'] < 3:
                    if random.random() < 0.4:
                        action = 'rt'

                elif 13 <= hour < 19 and daily_counts['rt'] < 3:
                    if random.random() < 0.4:
                        action = 'rt'

                if action == 'post':
                    if 7 <= hour < 11:
                        daily_counts['posts']['morning'] += 1
                    elif 11 <= hour < 15:
                        daily_counts['posts']['noon'] += 1
                    elif 18 <= hour < 22:
                        daily_counts['posts']['evening'] += 1

                elif action == 'rt':
                    daily_counts['rt'] += 1

            if not action:
                print(f"⏰ 待機中 ({now.strftime('%H:%M')})")
                time.sleep(600)
                continue

            print(f"\n🔄 実行: {action}")

            try:
                if action == 'post':
                    print("📝 投稿開始")
                    #trends = fetch_trending_topics(page)
                    tweet_text = build_buzz_tweet(page)

                    print(f"投稿: {tweet_text[:50]}...")
                    post_tweet(page, tweet_text)
                    print("✓ 投稿完了")

                elif action == 'rt':
                    print("🔁 RT開始")
                    popular_tweets = fetch_popular_tweets(page)

                    print(f"件数: {len(popular_tweets)}")

                    if popular_tweets:
                        tweet_text, tweet_element = random.choice(popular_tweets)
                        retweet_tweet(page, tweet_element)
                    else:
                        print("RT対象なし")

            except Exception as e:
                print(f"✗ エラー: {e}")
                import traceback
                traceback.print_exc()

            wait_time = random.randint(30, 180)
            print(f"⏳ {wait_time // 60}分待機")
            time.sleep(wait_time)


if __name__ == "__main__":
    main()
