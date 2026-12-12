# UstaAka (MVP)

Temir konstruksiyalar (darvoza, eshik, naves, panjara) bo'yicha dizayn katalogi va ustalarni topish platformasi.

- **Sayt** (Django): katalog, dizayn sahifasi, hudud bo'yicha ustalar ro'yxati, zakaz formasi.
- **Telegram bot** (aiogram): ustaga zakaz xabari va tugmalar (qabul qildim / rad etaman). Usta botga shaxsiy havola orqali ulanadi.
- **Admin panel** (`/admin/`): hududlar, kategoriyalar, dizaynlar, ustalar, zakazlar.

## Tez ishga tushirish (lokal)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo      # namuna ma'lumot (haqiqiy ustalar emas)
python manage.py runserver
```

Sayt: http://127.0.0.1:8000/ , admin: http://127.0.0.1:8000/admin/

## Telegram botni ulash

1. @BotFather orqali bot yarating, tokenni oling.
2. `TELEGRAM_BOT_TOKEN` ni `.env` ga yozing (namuna: `.env.example`).
3. Botni ishga tushiring: `python -m bot.run`
4. Adminda ustani oching: `link_code` maydonini ko'ring va ustaga
   `https://t.me/<bot_username>?start=<link_code>` havolasini bering.
   Usta havolani ochsa, uning Telegrami do'koniga bog'lanadi.
5. Mijoz sayt orqali zakaz yuborsa, ustaga xabar tushadi.

## Serverga qo'yish (Docker)

```bash
cp .env.example .env   # qiymatlarni to'ldiring
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```

## Testlar

```bash
python manage.py test
```

## Keyingi qadamlar

- Yangi dizayn qo'shilganda mos ustalarga "yasay olasizmi?" xabari
- Ish tugagach mijozdan baho so'rash, sharhlar
- Premium joylashuvni boshqarish, ustalar darajasi (level) avtomatik
- Rasmlarni siqish (WebP), bir nechta rasm

## Bosh sahifa: darvoza va slayder
- Bosh sahifaga kirganda ikki tavaqali darvoza chiqadi, bosilsa ochiladi (bir sessiyada bir marta). Darvoza `catalog/templates/catalog/_gate*.html` da, SVG bilan chizilgan. Keyinchalik haqiqiy foto bilan almashtirish mumkin.
- Aylanib turuvchi slaydlar admin panelda **Slaydlar** bo'limidan boshqariladi: rasm, sarlavha, matn, havola, tartib, boshlanish/tugash sanasi.

## Usta katalogi va profili
- Umumiy katalog (Dizaynlar) admin tomonidan yig'iladi. Usta botga ulangach **📋 Katalogim** orqali o'zi yasay oladiganlarini belgilaydi (✅/➕) va narxini yozadi.
- Katalogda yo'q mahsulotni usta **➕ Yangi mahsulot** orqali qo'shadi (nom, kategoriya, rasm, tavsif, narx). U darhol saytda chiqadi, lekin `needs_review` belgisi bilan adminga xabar boradi.
- Admin: Dizaynlar ro'yxatida "Tekshirilishi kerak" filtri; "Tekshirildi deb belgilash" va "Nashrdan olib tashlash" amallari.
- Har bir ustaning profil sahifasi: `/usta/<slug>/`. Mahsulot sahifasida uni qo'shgan usta va barcha ustalar profil havolasi bilan ko'rinadi.
- Admin xabarlari uchun muhit o'zgaruvchilari: `TELEGRAM_ADMIN_CHAT_ID` (o'z chat ID'ingiz, @userinfobot orqali bilib oling) va `SITE_URL`.

## Admin panel (`/admin/`)
To'liq o'zbekcha va soddalashtirilgan. Bosh sahifada qisqa hisobot (yangi zakazlar, tekshirilishi kerak mahsulotlar, botga ulanmagan ustalar). Ustalar bo'limida: tasdiqlash, 30 kunlik premium berish, yashirish; ustaning kartasida botga ulanish havolasi ko'rinadi. Mahsulotlar bo'limida: rasm bilan ro'yxat, tekshirildi deb belgilash, saytdan yashirish. Zakazlar faqat ko'riladi (holatini o'zgartirish mumkin). "Havola nomi" (slug) avtomatik yaratiladi. Tarjima fayli: `locale/uz/LC_MESSAGES/django.po` (o'zgartirsangiz `.mo` ni qayta kompilyatsiya qiling).

## Darvoza konstruktori (`/konstruktor/`)

Mijoz 5 qadamda darvoza yig'adi: shakl, profil, material, lazer gul, rang va o'lcham. Tasvir brauzerda
(`gateart.js`) faqat ustalar yasay oladigan qismlardan chiziladi. Narx `catalog/builder.py` da hisoblanadi:
katalogdagi eng o'xshash darvoza topiladi (lazer naqshi va material bo'yicha), uning (ustalar) narxi
maydonga ko'paytirilib, farqlar (material, naqsh, ramka, kalitka, arka, surma) bilan sozlanadi.

O'xshash darvoza topilishi uchun admin panelda darvoza mahsulotlarida **"Darvoza konstruktori uchun"**
bo'limidagi *lazer naqshi* va *material turi* belgilanadi. Belgisiz mahsulotlar o'xshashlikda qatnashmaydi.
Mijozning loyihasi zakazning izohiga yoziladi.
