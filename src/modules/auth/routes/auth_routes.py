import logging

from quart import Blueprint

from modules.auth.controllers.auth_controller import AuthController

logger = logging.getLogger(__name__)

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.post("/register")
async def register():
    logger.info("📡 Endpoint hit: POST /auth/register")
    return await AuthController.register()


@auth_bp.post("/verify-email")
async def verify_email():
    logger.info("📡 Endpoint hit: POST /auth/verify-email")
    return await AuthController.verify_email()


@auth_bp.post("/resend-otp")
async def resend_otp():
    logger.info("📡 Endpoint hit: POST /auth/resend-otp")
    return await AuthController.resend_otp()


@auth_bp.post("/forgot-password")
async def forgot_password():
    logger.info("📡 Endpoint hit: POST /auth/forgot-password")
    return await AuthController.forgot_password()


@auth_bp.put("/reset-password")
async def reset_password():
    logger.info("📡 Endpoint hit: PUT /auth/reset-password")
    return await AuthController.reset_password()


@auth_bp.put("/change-password")
async def change_password():
    logger.info("📡 Endpoint hit: PUT /auth/change-password")
    return await AuthController.change_password()


@auth_bp.post("/login")
async def login():
    logger.info("📡 Endpoint hit: POST /auth/login")
    return await AuthController.login()


@auth_bp.post("/refresh-token")
async def refresh_token():
    logger.info("📡 Endpoint hit: POST /auth/refresh-token")
    return await AuthController.refresh_token()


@auth_bp.delete("/logout")
async def logout():
    logger.info("📡 Endpoint hit: POST /auth/logout")
    return await AuthController.logout()
