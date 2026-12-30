# Sartarosh boti

## Ishga tushirish
1. Python 3.10+ o'rnating.
2. `pip install -r requirements.txt`
3. `.env.example` faylidan nusxa olib, nomini `.env` qiling:
   - `BOT_TOKEN` — @BotFather bergan token
   - `ADMIN_IDS` — Telegram ID raqamingiz (@userinfobot ko'rsatadi), bir nechta bo'lsa vergul bilan
4. `python bot.py`
5. Botda `/start`, admin uchun `/admin`.

## Birinchi sozlash
`/admin` orqali xizmatlar, narxlar, ustalar, manzil va telefonni o'zingiznikiga o'zgartiring.
Hozirgi narx va ismlar namuna.

## Eslatma
- Rangli tugmalar Telegram'ning yangi versiyalarida ko'rinadi.
- Bot kompyuter yoki server yoniq turgandagina ishlaydi.

## Web App (ixtiyoriy)
1. GitHub'da Public repository oching va faqat `webapp/index.html` faylini yuklang (`.env` ni yuklamang!).
2. Settings → Pages → Branch: main → Save.
3. Chiqqan manzilni `.env` ga yozing: `WEBAPP_URL=https://nomingiz.github.io/sartarosh-app/`
4. Botni qayta ishga tushiring va `/start` bosing. "📱 Onlayn bron" tugmasi chiqadi.

## Natijalar bo'limi
Mijoz rasm yuboradi, admin tasdiqlaydi, bot uni GitHub'dagi sayt repository'siga qo'yadi.
`.env` ga:
    GITHUB_REPO=bunyodWeb22/ustabarber_webapp
    GITHUB_TOKEN=...
Token: GitHub → Settings → Developer settings → Fine-grained tokens → Generate new token →
Only select repositories: faqat sayt repository'si → Permissions → Contents: Read and write.
Tokenni hech kimga yubormang va GitHub'ga yuklamang.
