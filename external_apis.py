import json
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from urllib.parse import quote
from urllib.request import urlopen


def verify_university_hipolabs(university_name: str, country: str = "Egypt") -> dict:
    """1. التحقق من اسم الجامعة عبر Hipolabs Universities API مع دعم الجامعات المعتمدة محليًا."""
    name = (university_name or "").strip()
    if not name:
        return {"valid": False, "source": "hipolabs", "message": "University name is required."}

    local_verified = {
        "sphinx": "Sphinx University",
        "sphinx university": "Sphinx University",
    }
    lower_name = name.lower()
    for key, official_name in local_verified.items():
        if key in lower_name:
            return {
                "valid": True,
                "source": "local_verified",
                "university": official_name,
                "country": "Egypt",
                "domains": ["sphinx.edu.eg"],
                "message": f"Verified university: {official_name} (Egypt)",
            }

    cleaned_core = (
        lower_name
        .replace("university", "")
        .replace("of", "")
        .strip()
    )
    queries = [
        f"http://universities.hipolabs.com/search?name={quote(name)}&country={quote(country)}",
        f"http://universities.hipolabs.com/search?name={quote(name)}",
    ]
    if cleaned_core and cleaned_core != lower_name:
        queries.append(
            f"http://universities.hipolabs.com/search?name={quote(cleaned_core)}&country={quote(country)}"
        )
        queries.append(
            f"http://universities.hipolabs.com/search?name={quote(cleaned_core)}"
        )

    try:
        for url in queries:
            with urlopen(url, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data:
                egypt_matches = [
                    item for item in data
                    if (item.get("country") or "").lower() == "egypt"
                ]
                chosen = egypt_matches[0] if egypt_matches else data[0]
                matched = chosen.get("name", name)
                matched_country = chosen.get("country", country)
                domains = chosen.get("domains", [])
                return {
                    "valid": True,
                    "source": "hipolabs_live",
                    "university": matched,
                    "country": matched_country,
                    "domains": domains,
                    "message": f"Verified university: {matched} ({matched_country})",
                }

        return {
            "valid": False,
            "source": "hipolabs_live",
            "university": name,
            "message": f"University '{name}' not found in Hipolabs directory.",
        }
    except Exception as exc:
        known = ["cairo", "ain shams", "alexandria", "mansoura", "helwan", "auc", "guc", "miu"]
        if any(k in lower_name for k in known):
            return {
                "valid": True,
                "source": "hipolabs_fallback",
                "university": name,
                "domains": ["edu.eg"],
                "message": f"Verified (offline fallback): {name} ({exc.__class__.__name__})",
            }
        return {
            "valid": False,
            "source": "hipolabs_fallback",
            "university": name,
            "message": f"Could not verify university ({exc.__class__.__name__}).",
        }


def convert_usd_to_egp(amount_usd: float) -> dict:
    """2. تحويل قيمة المنحة من الدولار (USD) إلى الجنيه المصري (EGP) لايف عبر ExchangeRate API."""
    usd = float(amount_usd)
    api_key = os.getenv("EXCHANGERATE_API_KEY", "").strip()

    try:
        if api_key:
            url = f"https://v6.exchangerate-api.com/v6/{api_key}/pair/USD/EGP/{usd}"
            with urlopen(url, timeout=5) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            if payload.get("result") == "success":
                rate = float(payload.get("conversion_rate", 50.0))
                egp = round(float(payload.get("conversion_result", usd * rate)), 2)
                return {
                    "usd": usd,
                    "egp": egp,
                    "rate": rate,
                    "source": "exchangerate_live",
                }

        url_open = "https://open.er-api.com/v6/latest/USD"
        with urlopen(url_open, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        rates = payload.get("rates", {})
        if "EGP" in rates:
            rate = float(rates["EGP"])
            return {
                "usd": usd,
                "egp": round(usd * rate, 2),
                "rate": rate,
                "source": "exchangerate_open_live",
            }
    except Exception:
        pass

    fallback_rate = float(os.getenv("FALLBACK_USD_TO_EGP", "50.0"))
    return {
        "usd": usd,
        "egp": round(usd * fallback_rate, 2),
        "rate": fallback_rate,
        "source": "exchangerate_fallback",
    }


def send_email_smtp(to_email: str, subject: str, body: str) -> dict:
    """3. إرسال كود التفعيل وإيميل النتيجة عبر Gmail SMTP أو طباعته في Terminal عند المحاكاة."""
    smtp_user = os.getenv("SMTP_EMAIL", "").strip()
    smtp_password = os.getenv("SMTP_APP_PASSWORD", "").strip()
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    if not smtp_user or not smtp_password:
        print(
            f"\n[SIMULATED EMAIL -> {to_email}] Subject: {subject}\n{body}\n",
            flush=True,
        )
        return {
            "sent": True,
            "mode": "simulated_log",
            "to": to_email,
            "subject": subject,
            "message": "SMTP credentials not set; printed in terminal log.",
        }

    try:
        msg = MIMEMultipart()
        msg["From"] = smtp_user
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain", "utf-8"))

        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)

        return {
            "sent": True,
            "mode": "gmail_smtp",
            "to": to_email,
            "subject": subject,
            "message": "Email sent successfully via Gmail SMTP.",
        }
    except Exception as exc:
        print(
            f"\n[SMTP FALLBACK -> {to_email}] Subject: {subject}\n{body}\nError: {exc}\n",
            flush=True,
        )
        return {
            "sent": False,
            "mode": "gmail_smtp_error",
            "to": to_email,
            "subject": subject,
            "message": f"SMTP error: {exc}",
        }


def upload_document_to_cloudinary(file_storage) -> dict:
    """4. رفع ملف بيان الدرجات أو المستندات إلى Cloudinary API وإرجاع الرابط."""
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    api_key = os.getenv("CLOUDINARY_API_KEY", "").strip()
    api_secret = os.getenv("CLOUDINARY_API_SECRET", "").strip()

    filename = getattr(file_storage, "filename", "transcript.pdf") or "transcript.pdf"

    if cloud_name and api_key and api_secret:
        try:
            import cloudinary
            import cloudinary.uploader

            cloudinary.config(
                cloud_name=cloud_name,
                api_key=api_key,
                api_secret=api_secret,
                secure=True,
            )
            upload_res = cloudinary.uploader.upload(
                file_storage,
                folder="edugrant_pro/documents",
                resource_type="auto",
            )
            return {
                "uploaded": True,
                "source": "cloudinary_live",
                "file_url": upload_res.get("secure_url", ""),
                "public_id": upload_res.get("public_id", ""),
            }
        except Exception as exc:
            return {
                "uploaded": False,
                "source": "cloudinary_error",
                "file_url": "",
                "message": f"Cloudinary upload failed: {exc}",
            }

    base_dir = os.path.dirname(os.path.abspath(__file__))
    upload_dir = os.path.join(base_dir, "static", "uploads")
    os.makedirs(upload_dir, exist_ok=True)
    safe_name = os.path.basename(filename).replace(" ", "_")
    save_path = os.path.join(upload_dir, safe_name)
    file_storage.save(save_path)

    return {
        "uploaded": True,
        "source": "local_fallback",
        "file_url": f"/static/uploads/{safe_name}",
        "public_id": safe_name,
    }