import logging
import os
from typing import Optional

from azure.communication.email import EmailClient
from pydantic import BaseModel

from config import Config
from shared.utils.constants import VERIFICATION_EMAIL_VALIDITY

logger = logging.getLogger(__name__)


class EmailContentModel(BaseModel):
    subject: str
    plain_text: str
    html_content: str


class EmailContent:
    @staticmethod
    def _read_html_template(template_name: str) -> str:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(
            current_dir, "../../templates/email", template_name
        )
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()

    @classmethod
    def get_verification_email_content(
        cls, verification_code: str, valid_minutes: int = VERIFICATION_EMAIL_VALIDITY
    ) -> EmailContentModel:
        base_content = cls._read_html_template("index.html")
        otp_content = (
            cls._read_html_template("otp_verification_email.html")
            .replace("{verification_code}", verification_code)
            .replace("{valid_minutes}", str(valid_minutes))
        )
        html_content = base_content.replace("{content}", otp_content)
        plain_text = f"Verify your email\n\nPlease enter the following verification code to confirm your identity. This code is valid for {valid_minutes} minutes.\n\nYour verification code is: {verification_code}"

        return EmailContentModel(
            subject="Verification Code",
            plain_text=plain_text,
            html_content=html_content,
        )

    @classmethod
    def get_reset_password_email_content(
        cls, redirect_link: str, valid_minutes: int = VERIFICATION_EMAIL_VALIDITY
    ) -> EmailContentModel:
        base_content = cls._read_html_template("index.html")
        otp_content = (
            cls._read_html_template("forgot_password_email.html")
            .replace("{redirect_link}", redirect_link)
            .replace("{valid_minutes}", str(valid_minutes))
        )
        html_content = base_content.replace("{content}", otp_content)
        plain_text = f"Reset your password\n\nWe received a request to reset your password. Click the link below to proceed. This link is valid for {valid_minutes} minutes.\n\nReset Link: {redirect_link}"

        return EmailContentModel(
            subject="Reset Password", plain_text=plain_text, html_content=html_content
        )


class AzureEmailService:
    _instance: Optional["AzureEmailService"] = None
    client: EmailClient

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AzureEmailService, cls).__new__(cls)
            cls._instance.client = EmailClient.from_connection_string(
                Config.AZURE_COMMUNICATION_CONNECTION_STRING
            )
            logger.info("AzureEmailService initialized successfully.")
        else:
            logger.info("AzureEmailService instance already exists.")
        return cls._instance

    def __init__(self):
        pass

    async def _send_email(self, email: str, content: EmailContentModel):
        if not self.client:
            raise Exception("AzureEmailService client is not initialized.")

        message = {
            "senderAddress": Config.AZURE_EMAIL_SENDER_ADDRESS,
            "recipients": {"to": [{"address": email}]},
            "content": {
                "subject": content.subject,
                "plainText": content.plain_text,
                "html": content.html_content,
            },
        }

        poller = self.client.begin_send(message)
        result = poller.result()
        return result

    async def send_verification_email(
        self,
        email: str,
        verification_code: str,
        valid_minutes: int = VERIFICATION_EMAIL_VALIDITY,
    ):
        content = EmailContent.get_verification_email_content(
            verification_code, valid_minutes
        )
        return await self._send_email(
            email=email,
            content=content,
        )

    async def send_reset_password_email(
        self,
        email: str,
        redirect_link: str,
        valid_minutes: int = VERIFICATION_EMAIL_VALIDITY,
    ):
        content = EmailContent.get_reset_password_email_content(
            redirect_link, valid_minutes
        )
        return await self._send_email(
            email=email,
            content=content,
        )

    async def __aenter__(self):
        """Context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup resources"""
        if self.client:
            self.client.close()
