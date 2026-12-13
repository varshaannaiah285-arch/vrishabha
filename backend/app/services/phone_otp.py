from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hmac
import os
import re
import secrets
from typing import Any
import httpx
from fastapi import HTTPException, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models import PhoneOtpChallenge, User
from app.services.auth import VALID_ROLES, hash_password, hash_token, utcnow

INDIAN_MOBILE_REGEX = re.compile(r"^[6-9]\d{9}$")
RESEND_COOLDOWN_SECONDS = 45
OTP_TTL_SECONDS = 300
MAX_VERIFY_ATTEMPTS = 5
RATE_LIMIT_WINDOW_MINUTES = 15
RATE_LIMIT_MAX_REQUESTS = 5
REGISTRATION_TTL_SECONDS = 600


def _clean_env(name: str) -> str:
    val = (os.getenv(name) or "").strip()
    if val.startswith("your_"):
        return ""
    return val


def get_runtime_env() -> str:
    """Resolve current runtime environment name (defaults to development locally)."""
    for key in ("VRISHABHA_ENV", "APP_ENV", "ENVIRONMENT", "FASTAPI_ENV"):
        val = _clean_env(key).lower()
        if val:
            return val
    return "development"


def is_production_env() -> bool:
    """Strict guard ensuring mock OTP mode is never enabled in production."""
    return get_runtime_env() in {"prod", "production", "live"}


def is_demo_phone_otp_allowed() -> bool:
    """Allow simulated OTP verification ONLY outside production unless explicitly disabled."""
    if is_production_env():
        return False
    flag = _clean_env("ENABLE_DEMO_PHONE_OTP").lower()
    if flag in {"0", "false", "no", "off"}:
        return False
    return True


def get_configured_sms_provider() -> dict[str, Any] | None:
    """Return configured real SMS/OTP provider details, or None if unconfigured."""
    tw_sid = _clean_env("TWILIO_ACCOUNT_SID")
    tw_token = _clean_env("TWILIO_AUTH_TOKEN")
    tw_verify_sid = _clean_env("TWILIO_VERIFY_SERVICE_SID")
    tw_from = _clean_env("TWILIO_FROM_NUMBER")
    fast2sms_key = _clean_env("FAST2SMS_API_KEY")

    if tw_sid and tw_token and tw_verify_sid:
        return {
            "provider": "twilio_verify",
            "account_sid": tw_sid,
            "auth_token": tw_token,
            "verify_service_sid": tw_verify_sid,
        }
    if tw_sid and tw_token and tw_from:
        return {
            "provider": "twilio_sms",
            "account_sid": tw_sid,
            "auth_token": tw_token,
            "from_number": tw_from,
        }
    if fast2sms_key:
        return {
            "provider": "fast2sms",
            "api_key": fast2sms_key,
        }
    return None


def get_phone_auth_status() -> dict[str, Any]:
    cfg = get_configured_sms_provider()
    env_name = get_runtime_env()
    demo_allowed = is_demo_phone_otp_allowed()

    if cfg is not None:
        return {
            "configured": True,
            "demo_mode": False,
            "environment": env_name,
            "provider": cfg["provider"],
            "country_code": "+91",
            "cooldown_seconds": RESEND_COOLDOWN_SECONDS,
            "otp_ttl_seconds": OTP_TTL_SECONDS,
            "message": f"Real SMS OTP active via {cfg['provider']}.",
        }

    if demo_allowed:
        return {
            "configured": False,
            "demo_mode": True,
            "environment": env_name,
            "provider": "demo_mock",
            "country_code": "+91",
            "cooldown_seconds": RESEND_COOLDOWN_SECONDS,
            "otp_ttl_seconds": OTP_TTL_SECONDS,
            "message": (
                "DEMO MODE (Development Only): No SMS provider is configured, so OTPs are generated "
                "locally for testing and no real SMS is sent. Set TWILIO_* or FAST2SMS_API_KEY in "
                "backend/.env to switch automatically to live SMS delivery."
            ),
        }

    return {
        "configured": False,
        "demo_mode": False,
        "environment": env_name,
        "provider": None,
        "country_code": "+91",
        "cooldown_seconds": RESEND_COOLDOWN_SECONDS,
        "otp_ttl_seconds": OTP_TTL_SECONDS,
        "message": (
            "SMS OTP service is unavailable in production because no SMS provider credentials are configured."
        ),
    }


def normalize_indian_phone(raw_phone: str) -> str:
    digits = re.sub(r"[\s\-()]", "", raw_phone or "")
    if digits.startswith("+91"):
        national = digits[3:]
    elif digits.startswith("91") and len(digits) == 12:
        national = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        national = digits[1:]
    else:
        national = digits

    if not INDIAN_MOBILE_REGEX.match(national):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please enter a valid 10-digit Indian mobile number starting with 6–9 (+91).",
        )
    return f"+91{national}"


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def send_phone_otp(db: Session, raw_phone: str) -> dict[str, Any]:
    phone_e164 = normalize_indian_phone(raw_phone)
    cfg = get_configured_sms_provider()
    demo_mode = False

    if cfg is None:
        if not is_demo_phone_otp_allowed():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "SMS OTP service is not configured for production. Configure TWILIO_ACCOUNT_SID, "
                    "TWILIO_AUTH_TOKEN, and TWILIO_VERIFY_SERVICE_SID (or TWILIO_FROM_NUMBER / FAST2SMS_API_KEY)."
                ),
            )
        demo_mode = True

    now = utcnow()
    latest = (
        db.query(PhoneOtpChallenge)
        .filter(
            PhoneOtpChallenge.phone_e164 == phone_e164,
            PhoneOtpChallenge.consumed.is_(False),
            PhoneOtpChallenge.provider != "pending_reg",
        )
        .order_by(desc(PhoneOtpChallenge.created_at), desc(PhoneOtpChallenge.id))
        .first()
    )
    if latest and _as_utc(latest.resend_available_at) > now:
        wait_sec = int((_as_utc(latest.resend_available_at) - now).total_seconds()) + 1
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Please wait {wait_sec} seconds before requesting another OTP.",
        )

    window_start = now - timedelta(minutes=RATE_LIMIT_WINDOW_MINUTES)
    recent_requests = (
        db.query(PhoneOtpChallenge)
        .filter(
            PhoneOtpChallenge.phone_e164 == phone_e164,
            PhoneOtpChallenge.created_at >= window_start,
            PhoneOtpChallenge.provider != "pending_reg",
        )
        .count()
    )
    if recent_requests >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Too many OTP requests for this number. Please wait up to "
                f"{RATE_LIMIT_WINDOW_MINUTES} minutes before trying again."
            ),
        )

    otp_hash: str | None = None
    demo_otp_code: str | None = None
    provider = "demo_mock" if demo_mode else cfg["provider"]

    if demo_mode:
        otp_code = f"{secrets.randbelow(900000) + 100000}"
        otp_hash = hash_token(f"{phone_e164}:{otp_code}")
        demo_otp_code = otp_code
    else:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if provider == "twilio_verify":
                url = f"https://verify.twilio.com/v2/Services/{cfg['verify_service_sid']}/Verifications"
                resp = await client.post(
                    url,
                    auth=(cfg["account_sid"], cfg["auth_token"]),
                    data={"To": phone_e164, "Channel": "sms"},
                )
                if resp.status_code not in {200, 201}:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="SMS verification service rejected the OTP dispatch request. Check Twilio Verify credentials.",
                    )
            else:
                otp_code = f"{secrets.randbelow(900000) + 100000}"
                otp_hash = hash_token(f"{phone_e164}:{otp_code}")

                if provider == "twilio_sms":
                    url = f"https://api.twilio.com/2010-04-01/Accounts/{cfg['account_sid']}/Messages.json"
                    resp = await client.post(
                        url,
                        auth=(cfg["account_sid"], cfg["auth_token"]),
                        data={
                            "To": phone_e164,
                            "From": cfg["from_number"],
                            "Body": f"Your VRISHABHA verification OTP is {otp_code}. Valid for 5 minutes. Do not share it.",
                        },
                    )
                    if resp.status_code not in {200, 201}:
                        raise HTTPException(
                            status_code=status.HTTP_502_BAD_GATEWAY,
                            detail="Twilio SMS failed to send OTP. Verify TWILIO_FROM_NUMBER and account balance.",
                        )
                elif provider == "fast2sms":
                    national_10 = phone_e164[-10:]
                    resp = await client.post(
                        "https://www.fast2sms.com/dev/bulkV2",
                        headers={"authorization": cfg["api_key"]},
                        json={
                            "route": "otp",
                            "variables_values": otp_code,
                            "numbers": national_10,
                        },
                    )
                    if resp.status_code != 200 or not resp.json().get("return", False):
                        raise HTTPException(
                            status_code=status.HTTP_502_BAD_GATEWAY,
                            detail="Fast2SMS failed to send OTP. Check FAST2SMS_API_KEY configuration.",
                        )

    # Mark any previous unconsumed challenges for this phone as consumed
    db.query(PhoneOtpChallenge).filter(
        PhoneOtpChallenge.phone_e164 == phone_e164,
        PhoneOtpChallenge.consumed.is_(False),
    ).update({"consumed": True})

    challenge = PhoneOtpChallenge(
        phone_e164=phone_e164,
        otp_hash=otp_hash,
        provider=provider,
        attempts=0,
        consumed=False,
        resend_available_at=now + timedelta(seconds=RESEND_COOLDOWN_SECONDS),
        expires_at=now + timedelta(seconds=OTP_TTL_SECONDS),
        created_at=now,
    )
    db.add(challenge)
    db.commit()

    if demo_mode:
        return {
            "status": "demo_otp_generated",
            "phone_number": phone_e164,
            "provider": "demo_mock",
            "demo_mode": True,
            "sms_dispatched": False,
            "demo_otp": demo_otp_code,
            "cooldown_seconds": RESEND_COOLDOWN_SECONDS,
            "expires_in_seconds": OTP_TTL_SECONDS,
            "message": (
                f"DEMO MODE (Development Only): No SMS was sent to {phone_e164}. "
                "Use the generated development OTP shown below to verify."
            ),
        }

    return {
        "status": "otp_sent",
        "phone_number": phone_e164,
        "provider": provider,
        "demo_mode": False,
        "sms_dispatched": True,
        "cooldown_seconds": RESEND_COOLDOWN_SECONDS,
        "expires_in_seconds": OTP_TTL_SECONDS,
        "message": f"Verification OTP sent via SMS to {phone_e164}.",
    }


async def verify_phone_otp(
    db: Session,
    raw_phone: str,
    otp_code: str,
    full_name: str | None = None,
    role: str = "Citizen",
) -> dict[str, Any]:
    phone_e164 = normalize_indian_phone(raw_phone)
    cfg = get_configured_sms_provider()

    if cfg is None and not is_demo_phone_otp_allowed():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SMS OTP service is not configured on the server for production.",
        )

    challenge = (
        db.query(PhoneOtpChallenge)
        .filter(
            PhoneOtpChallenge.phone_e164 == phone_e164,
            PhoneOtpChallenge.consumed.is_(False),
            PhoneOtpChallenge.provider != "pending_reg",
        )
        .order_by(desc(PhoneOtpChallenge.created_at), desc(PhoneOtpChallenge.id))
        .first()
    )
    if not challenge:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active OTP request found for this phone number. Please request a new OTP.",
        )

    if challenge.provider == "demo_mock" and is_production_env():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Development demo OTP challenges cannot be verified in production.",
        )

    now = utcnow()
    if _as_utc(challenge.expires_at) <= now:
        challenge.consumed = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This OTP has expired. Please request a new OTP.",
        )

    if challenge.attempts >= MAX_VERIFY_ATTEMPTS:
        challenge.consumed = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
        )

    clean_otp = re.sub(r"\s+", "", otp_code or "")
    if not clean_otp.isdigit() or len(clean_otp) < 4:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please enter a valid numeric verification OTP.",
        )

    verified_ok = False
    if challenge.provider == "twilio_verify":
        if not cfg or cfg["provider"] != "twilio_verify":
            raise HTTPException(status_code=503, detail="Twilio Verify configuration changed.")
        url = f"https://verify.twilio.com/v2/Services/{cfg['verify_service_sid']}/VerificationCheck"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                auth=(cfg["account_sid"], cfg["auth_token"]),
                data={"To": phone_e164, "Code": clean_otp},
            )
            if resp.status_code == 200 and resp.json().get("status") == "approved":
                verified_ok = True
    else:
        expected = challenge.otp_hash or ""
        candidate = hash_token(f"{phone_e164}:{clean_otp}")
        verified_ok = bool(expected) and hmac.compare_digest(expected, candidate)

    if not verified_ok:
        challenge.attempts += 1
        db.commit()
        remaining = max(0, MAX_VERIFY_ATTEMPTS - challenge.attempts)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid verification OTP. {remaining} attempt(s) remaining.",
        )

    challenge.consumed = True
    user = db.query(User).filter(User.phone_number == phone_e164).first()
    if user:
        if not user.is_active:
            db.commit()
            raise HTTPException(status_code=403, detail="This account has been deactivated.")
        user.phone_verified = True
        db.commit()
        db.refresh(user)
        return {"user": user, "is_new_user": False, "requires_registration": False}

    # New user: if full_name is explicitly supplied, create immediately;
    # otherwise issue a short-lived cryptographic registration token so the user completes registration.
    clean_name = (full_name or "").strip()
    if not clean_name:
        reg_token = f"vreg_{secrets.token_urlsafe(32)}"
        reg_challenge = PhoneOtpChallenge(
            phone_e164=phone_e164,
            otp_hash=hash_token(f"{phone_e164}:{reg_token}"),
            provider="pending_reg",
            attempts=0,
            consumed=False,
            resend_available_at=now,
            expires_at=now + timedelta(seconds=REGISTRATION_TTL_SECONDS),
            created_at=now,
        )
        db.add(reg_challenge)
        db.commit()
        return {
            "user": None,
            "is_new_user": True,
            "requires_registration": True,
            "registration_token": reg_token,
            "phone_number": phone_e164,
        }

    user = _create_phone_user(db=db, phone_e164=phone_e164, full_name=clean_name, role=role, now=now)
    return {"user": user, "is_new_user": True, "requires_registration": False}


def complete_phone_registration(
    db: Session,
    raw_phone: str,
    registration_token: str,
    full_name: str,
    role: str = "Citizen",
) -> User:
    phone_e164 = normalize_indian_phone(raw_phone)
    clean_name = (full_name or "").strip()
    if len(clean_name) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please enter your full name (at least 2 characters) to complete registration.",
        )

    existing = db.query(User).filter(User.phone_number == phone_e164).first()
    if existing:
        if not existing.is_active:
            raise HTTPException(status_code=403, detail="This account has been deactivated.")
        return existing

    reg_challenge = (
        db.query(PhoneOtpChallenge)
        .filter(
            PhoneOtpChallenge.phone_e164 == phone_e164,
            PhoneOtpChallenge.provider == "pending_reg",
            PhoneOtpChallenge.consumed.is_(False),
        )
        .order_by(desc(PhoneOtpChallenge.created_at), desc(PhoneOtpChallenge.id))
        .first()
    )
    if not reg_challenge:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone verification session not found. Please verify your phone OTP again.",
        )

    now = utcnow()
    if _as_utc(reg_challenge.expires_at) <= now:
        reg_challenge.consumed = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Registration session expired. Please verify your phone OTP again.",
        )

    expected = reg_challenge.otp_hash or ""
    candidate = hash_token(f"{phone_e164}:{registration_token.strip()}")
    if not expected or not hmac.compare_digest(expected, candidate):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone verification token.",
        )

    reg_challenge.consumed = True
    return _create_phone_user(db=db, phone_e164=phone_e164, full_name=clean_name, role=role, now=now)


def _create_phone_user(
    db: Session,
    phone_e164: str,
    full_name: str,
    role: str,
    now: datetime,
) -> User:
    chosen_role = role if role in VALID_ROLES else "Citizen"
    synthetic_email = f"phone_{phone_e164.lstrip('+')}@phone.vrishabha.local"
    user = User(
        full_name=full_name,
        email=synthetic_email,
        phone_number=phone_e164,
        phone_verified=True,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role=chosen_role,
        is_active=True,
        created_at=now,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
