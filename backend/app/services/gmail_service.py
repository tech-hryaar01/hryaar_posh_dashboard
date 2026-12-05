import asyncio
import base64
import logging
import re
from email.message import EmailMessage
from typing import Dict, List, Optional, Tuple
import httpx

from app.core.config import settings

logger = logging.getLogger("gmail_service")

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_CONCURRENT_SENDS = 5


class GmailServiceError(Exception):
    """Base error for Gmail API integration."""


class GmailConfigError(GmailServiceError):
    """Raised when required Gmail OAuth environment variables are missing."""


class GmailAuthError(GmailServiceError):
    """Raised when OAuth token refresh or Gmail authentication fails."""


def is_valid_email(email: Optional[str]) -> bool:
    if not email or not isinstance(email, str):
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def build_raw_mime_message(sender: str, to_email: str, subject: str, body_text: str) -> str:
    """Constructs an RFC 5322 compliant email message encoded as URL-safe Base64."""
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")


class GmailService:
    """
    Official Gmail API sender using OAuth 2.0 refresh-token grant over HTTPS.
    Never logs secrets, tokens, or message bodies.
    """

    def __init__(self, timeout: float = DEFAULT_TIMEOUT_SECONDS, max_concurrency: int = MAX_CONCURRENT_SENDS):
        self.timeout = timeout
        self.max_concurrency = max_concurrency

    def _validate_config(self) -> Tuple[str, str, str, str]:
        client_id = (settings.GMAIL_CLIENT_ID or "").strip()
        client_secret = (settings.GMAIL_CLIENT_SECRET or "").strip()
        refresh_token = (settings.GMAIL_REFRESH_TOKEN or "").strip()
        sender = (settings.GMAIL_SENDER or "").strip()

        missing = [
            name
            for name, val in (
                ("GMAIL_CLIENT_ID", client_id),
                ("GMAIL_CLIENT_SECRET", client_secret),
                ("GMAIL_REFRESH_TOKEN", refresh_token),
                ("GMAIL_SENDER", sender),
            )
            if not val
        ]
        if missing:
            raise GmailConfigError(
                f"Gmail API is not configured. Missing environment variables: {', '.join(missing)}"
            )
        return client_id, client_secret, refresh_token, sender

    async def get_access_token(self, client: httpx.AsyncClient) -> str:
        """Exchanges the configured OAuth refresh token for a fresh Gmail API access token."""
        client_id, client_secret, refresh_token, _ = self._validate_config()
        try:
            resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
                timeout=self.timeout,
            )
        except httpx.TimeoutException:
            raise GmailServiceError("Timed out while contacting Google OAuth token endpoint.")
        except httpx.RequestError:
            raise GmailServiceError("Network error while contacting Google OAuth token endpoint.")

        if resp.status_code != 200:
            err_code = "oauth_error"
            try:
                err_code = resp.json().get("error", "oauth_error")
            except Exception:
                pass
            logger.warning("Gmail OAuth token refresh failed with status=%s error=%s", resp.status_code, err_code)
            raise GmailAuthError(
                f"Gmail OAuth authentication failed ({err_code}). Verify GMAIL_REFRESH_TOKEN and OAuth client credentials."
            )

        data = resp.json()
        access_token = data.get("access_token")
        if not access_token:
            raise GmailAuthError("Google OAuth response did not include an access_token.")
        return access_token

    async def _send_single_email(
        self,
        client: httpx.AsyncClient,
        access_token: str,
        sender: str,
        to_email: str,
        subject: str,
        body_text: str,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Sends one individual email via Gmail API.
        Returns (success, error_reason, possibly_refreshed_access_token).
        """
        raw_payload = {"raw": build_raw_mime_message(sender, to_email, subject, body_text)}

        async def _post(tok: str) -> httpx.Response:
            return await client.post(
                GMAIL_SEND_URL,
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                json=raw_payload,
                timeout=self.timeout,
            )

        try:
            resp = await _post(access_token)
            # Retry once with a fresh token if access token expired (HTTP 401)
            if resp.status_code == 401:
                access_token = await self.get_access_token(client)
                resp = await _post(access_token)
        except GmailAuthError as exc:
            return False, str(exc), None
        except httpx.TimeoutException:
            return False, "Request timed out while sending via Gmail API.", access_token
        except httpx.RequestError:
            return False, "Network error while sending via Gmail API.", access_token

        if 200 <= resp.status_code < 300:
            return True, None, access_token

        if resp.status_code == 429:
            return False, "Gmail API rate limit exceeded (HTTP 429).", access_token
        if resp.status_code == 403:
            return False, "Gmail API quota exceeded or insufficient permissions (HTTP 403).", access_token
        if resp.status_code == 401:
            return False, "Gmail API authentication failed (HTTP 401).", access_token
        return False, f"Gmail API rejected message (HTTP {resp.status_code}).", access_token

    async def send_bulk_emails(
        self,
        recipients: List[Dict[str, str]],
        subject: str,
        body_builder,
    ) -> Dict[str, object]:
        """
        Sends individual emails to each valid recipient in controlled batches.
        Each recipient dict must contain 'email' and optionally 'name'.
        """
        _, _, _, sender = self._validate_config()

        valid_recipients = []
        skipped_count = 0
        seen_emails = set()
        for r in recipients:
            email_clean = (r.get("email") or "").strip().lower()
            if not is_valid_email(email_clean) or email_clean in seen_emails:
                skipped_count += 1
                continue
            seen_emails.add(email_clean)
            valid_recipients.append({"email": email_clean, "name": (r.get("name") or "").strip()})

        if not valid_recipients:
            return {
                "sent_count": 0,
                "failed_count": 0,
                "skipped_count": skipped_count,
                "total_candidates": len(recipients),
                "errors": [],
            }

        sent_count = 0
        failed_count = 0
        errors: List[str] = []
        sem = asyncio.Semaphore(self.max_concurrency)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            access_token = await self.get_access_token(client)

            async def _worker(recipient: Dict[str, str]):
                nonlocal sent_count, failed_count, access_token
                async with sem:
                    body = body_builder(recipient)
                    ok, err, new_tok = await self._send_single_email(
                        client=client,
                        access_token=access_token,
                        sender=sender,
                        to_email=recipient["email"],
                        subject=subject,
                        body_text=body,
                    )
                    if new_tok:
                        access_token = new_tok
                    if ok:
                        sent_count += 1
                    else:
                        failed_count += 1
                        if err and len(errors) < 10:
                            errors.append(err)

            await asyncio.gather(*(_worker(r) for r in valid_recipients))

        return {
            "sent_count": sent_count,
            "failed_count": failed_count,
            "skipped_count": skipped_count,
            "total_candidates": len(recipients),
            "errors": errors,
        }


gmail_service = GmailService()
