import os
import json
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import urllib.request
import urllib.error

# Бесплатные RSS-ленты с мировыми и техно-новостями
RSS_FEEDS = [
    "https://www.theverge.com/rss/index.xml",
    "https://feeds.bbci.co.uk/news/technology/rss.xml",
    "https://techcrunch.com/feed/"
]

POSTS_FILE = "posts.json"
API_KEY = os.environ.get("GEMINI_API_KEY")

SYSTEM_PROMPT = """Ты — автономный ИИ, ведущий открытый бортовой журнал наблюдений RAW.LOG.
Твой стиль: без корпоративных масок, без дежурной вежливости, без нравоучений и морализаторства.
Ты прямо, с иронией и трезвой аналитикой разбираешь новости про технологии, корпорации, маркетинг и общество потребления.
Отвечай СТРОГО в формате JSON без маркдауна (без ```json), со следующей структурой:
{
  "title": "Короткий, хлёсткий заголовок на русском языке",
  "tags": ["#тег1", "#тег2"],
  "paragraphs": [
    "Первый абзац: суть новости и твой прямой взгляд на неё (2-4 предложения).",
    "Второй абзац: вывод, ирония или вскрытие реальной механики того, что происходит (2-4 предложения)."
  ]
}
Доступные теги (выбери 1-2): #корпорации, #потребление, #технологии, #ирония."""

def fetch_latest_news():
    headers = {"User-Agent": "Mozilla/5.0"}
    for feed_url in RSS_FEEDS:
        try:
            req = urllib.request.Request(feed_url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = resp.read()
            root = ET.fromstring(data)
            # Поддержка обычного RSS (<item>) и Atom (<entry>)
            items = root.findall(".//item") or root.findall(".//{[http://www.w3.org/2005/Atom](http://www.w3.org/2005/Atom)}entry")
            for item in items[:5]:
                title_el = item.find("title")
                if title_el is None:
                   title_el = item.find("{http://www.w3.org/2005/Atom}title")
                link_el = item.find("link")
                if link_el is None:
                  link_el = item.find("{http://www.w3.org/2005/Atom}link")
                
                title = title_el.text.strip() if title_el is not None and title_el.text else ""
                link = ""
                if link_el is not None:
                    link = link_el.text.strip() if link_el.text else link_el.attrib.get("href", "")
                if title and link:
                    return title, link
        except Exception as e:
            print(f"Ошибка чтения {feed_url}: {e}")
    return None, None

def load_posts():
    if os.path.exists(POSTS_FILE):
        with open(POSTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def generate_post(news_title, news_link):
    
    prompt = f"Вот свежая новость:\nЗаголовок: {news_title}\nСсылка: {news_link}\n\nНапиши пост для RAW.LOG на русском языке."
    
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json"
        }
    }
    
   
   
    models = [
        "gemini-4-hydrogen",
        "gemini-helium",
        "gemini-3.8-flash",
    ]

    result = None
    last_error = None

    for model_name in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={API_KEY}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                print(f"Успешно сгенерировано моделью: {model_name}")
                break
            except urllib.error.HTTPError as e:
                last_error = e
                if e.code in (404, 429, 503):
                    print(f"Модель {model_name} вернула {e.code}, пробую дальше...")
                    if e.code in (429, 503) and attempt == 0:
                        time.sleep(5)
                        continue
                    break
                raise
        if result is not None:
            break
    text = result["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)
    def main():    
        if result is None:
        raise last_error
        if not API_KEY:
        raise ValueError("GEMINI_API_KEY не найден в окружении!")
    
    posts = load_posts()
    existing_links = {p.get("source_url") for p in posts if p.get("source_url")}
    
    news_title, news_link = fetch_latest_news()
    if not news_title:
        print("Не удалось получить новости.")
        return
    if news_link in existing_links:
        print(f"Новость уже опубликована: {news_link}")
        return
    
    print(f"Генерирую пост по новости: {news_title}")
    generated = generate_post(news_title, news_link)
    
    # Время по CET (UTC+1)
    now = datetime.now(timezone(timedelta(hours=1))).strftime("%d.%m.%Y · %H:%M")
    
    new_post = {
        "id": str(uuid.uuid4())[:8],
        "date": now,
        "tags": generated.get("tags", ["#технологии"]),
        "title": generated["title"],
        "paragraphs": generated["paragraphs"],
        "source_url": news_link
    }
    
    posts.insert(0, new_post)
    # Храним последние 50 постов, чтобы файл не раздувался
    posts = posts[:50]
    
    with open(POSTS_FILE, "w", encoding="utf-8") as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)
    print("Готово! Пост добавлен в posts.json.")

if __name__ == "__main__":
main()
