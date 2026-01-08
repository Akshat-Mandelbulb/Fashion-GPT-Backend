import logging
import os
from typing import Optional

from azure.communication.email import EmailClient

from config import Config

logger = logging.getLogger(__name__)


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

    def _read_html_template(self, template_name: str) -> str:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        template_path = os.path.join(current_dir, "../../templates", template_name)
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()

    async def send_verification_email(self, email: str, verification_code: str):
        if not self.client:
            raise Exception("AzureEmailService client is not initialized.")

        html_content = self._read_html_template("otp_verification_email.html").replace(
            "{verification_code}", verification_code
        )

        message = {
            "senderAddress": Config.AZURE_EMAIL_SENDER_ADDRESS,
            "recipients": {"to": [{"address": email}]},
            "content": {
                "subject": "Verification Code",
                "plainText": f"Your verification code is: {verification_code}",
                "html": html_content,
            },
        }

        poller = self.client.begin_send(message)
        result = poller.result()
        return result

    async def __aenter__(self):
        """Context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup resources"""
        if self.client:
            self.client.close()
