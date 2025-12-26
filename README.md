# Deneme Anket Projesi

Basit bir Flask uygulaması: admin girişi, anket formu ve alınan cevapların listelenmesi.

Admin kimlik bilgileri (örnek):

- kullanıcı: `admin`
- parola: `secret123`

Kurulum ve çalıştırma:

1. Ortam değişkenlerini ayarlayın (örnek):

```bash
export MONGODB_URI="your-mongodb-uri-here"
export ADMIN_USER=admin
export ADMIN_PASS=secret123
export SECRET_KEY="change-this-secret"
# Optionally set SMTP_USER and SMTP_PASS if you use email features
export SMTP_USER="your-smtp-user"
export SMTP_PASS="your-smtp-pass"

For the password-reset feature, set the admin email (default `sldrknsss@gmail.com`) or override:

```bash
export ADMIN_EMAIL="sldrknsss@gmail.com"

Alternatively you can create a `.env` file in the project root (not committed) with the keys from `.env.example` and the app will load it automatically.

To test SMTP from the app after logging in as admin, visit `/admin/test_smtp` which will attempt to send a test message to the admin email and show diagnostic output.
```
```

2. Sanal ortam oluşturun ve bağımlılıkları yükleyin:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

3. Uygulamayı çalıştırın:

```bash
python app.py
```

Uygulama çalışınca tarayıcıda `http://127.0.0.1:5000` adresini açın.

Notlar:
- Uygulama `MONGODB_URI` ortam değişkeni ile MongoDB Atlas'e bağlanır. Belirtilen URI kullanılarak `form` veritabanı ve `anket` koleksiyonu kullanılır.
- Güvenlik: kimlik bilgilerini `.env` dosyasına koymayı tercih ediyorsanız, `.env` dosyasını `.gitignore`'a ekleyin ve paylaşmayın.
