# TransitCare AI
1. Start MySQL in XAMPP and run database/schema.sql in phpMyAdmin.
2. pip install -r requirements.txt
3. python app.py  then open http://127.0.0.1:5000
Different MySQL password: set DATABASE_URL=mysql+pymysql://root:PASSWORD@localhost/transitcare

Demo logins (password Demo@123): admin@demo.in, passenger@demo.in, driver1..5@demo.in, conductor1..5@demo.in

Sample data: staff profiles, DEMO- buses and departure times (3 per bus, not real timings). Complaint classifier is trained on a tiny demo dataset.
Internet is needed for Bootstrap, icons and charts.

Routes 5-8 are sample return routes (same stops reversed, same buses, 2 hours after each departure).

## Live location from a driver's phone
Set the environment variable HTTPS=1 and run python app.py. On the same Wi-Fi open https://LAPTOP-IP:5000,
accept the certificate warning, sign in as a driver, press Start duty and allow location.
Admin first saves stop locations on the Live map. "Simulate (demo)" is not real GPS.

Not included: ETA, crowd and maintenance prediction, chatbot, forgot password, PDF export, route editing.
