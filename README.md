# Smart Digital Meter (Flask + MySQL)

## 1. Setup (Windows / Linux / Mac)
1. Python 3.10+ aur MySQL Server + MySQL Workbench install hon.
2. Project folder mein terminal kholen:
   ```
   pip install -r requirements.txt
   ```
3. MySQL password set karein: `.env.example` ki copy bana kar usay `.env` naam dein (app.py ke saath, usi folder mein) aur `DB_PASS=` ke baad apna MySQL password likhein.
   - Password khali ho to `DB_PASS=` khali chhor dein. `schema.sql` Workbench mein chalana optional hai, app database khud bana leti hai.
4. Run:  `py app.py`   (error aaye to terminal mein saaf wajah likhi aati hai)
5. Browser: http://localhost:5000  → login **admin / admin123**

## 2. Demo speed (class mein dikhane ke liye)
Default: **1 simulated din = 24 second**, **1 month = 3 din (72 sec)**, **due date = 1 din**.
Tez karna ho:  `set SECONDS_PER_DAY=12` , `set MONTH_DAYS=2`.
Real values: `SECONDS_PER_DAY=86400`, `MONTH_DAYS=30`, `DUE_DAYS=10`.

## 3. Phone se QR scan karne ke liye
- Laptop aur mobile **same WiFi** par hon. App start hote hi "QR base URL" print karti hai (jaise http://192.168.1.5:5000).
- Windows Firewall mein Python/port 5000 allow karein. Agar IP galat aaye: `set BASE_URL=http://192.168.1.5:5000`.

## 4. Test karne ka tareeqa
1. Admin panel → **Live meters** → "Open display" (ye physical meter ki screen hai). Alag tab/mobile par bhi khol sakte hain.
2. Meter screen par load aur units khud barhte hain (database mein `readings` table mein har din save hote hain).
3. Month end par meter khud bill banata hai aur **QR code** screen par aa jata hai. (Bills page + SMS log mein entry.)
4. Mobile se QR scan karein → bill page khulta hai → method + number (11 digit, e.g. 03001234567) → **Pay**.
5. Payment confirmation message page par aur **SMS log** mein aata hai.
6. Bill pay na karein → due date ke baad meter khud **supply cut** kar deta hai (red screen, sirf QR).
7. Ab pay karein → supply foran **restore**, meter wapas CONNECTED.
8. Admin: Consumers page par add / edit / delete. Baqi sab pages sirf monitoring ke liye.

## 5. Project structure
| File | Kaam |
|---|---|
| `app.py` | Flask server + meter simulator (background thread) + APIs |
| `schema.sql` | MySQL tables: consumers, readings, bills, messages, settings |
| `templates/` | login, admin dashboard, bill (consumer mobile), meter display |
| `static/style.css` | design |

## 6. Meter ka automatic kaam (app.py → `step()`)
- Har simulated ghante: units count → `consumers` table update.
- Har din ke end par: daily reading → `readings` table.
- Month end: slab tariff (100 units @ Rs12, next 100 @ Rs16, baqi Rs22) + fixed Rs100 + 17% GST → `bills` table + SMS.
- Due date guzarne par unpaid bill → status DISCONNECTED.
- Payment par (`/api/bill/<id>/pay`): bill PAID, txn id/method/time save, SMS, supply restore.

## 7. Viva ke mumkina sawal
- **Real meter kaise hota?** Meter ESP32/GSM module se server ko readings bhejta aur relay se line cut/connect karta; yahan software simulation hai, logic wohi hai.
- **Payment real kyun nahi?** JazzCash/Easypaisa APIs merchant account mangti hain; yahan gateway simulate hai, real mein sirf `pay()` mein API call lagti hai.
- **Admin kya kar sakta hai?** Sirf monitor + consumer add/edit/delete. Reading/bill/payment sirf meter karta hai.
