import asyncio
from http.client import ACCEPTED, CREATED

from quart import Response, jsonify, request

from config import Config
from modules.auth.services.auth_service import AuthService
from modules.user.models.user_model import (
    ChangePasswordRequest,
    LoginUserRequest,
    RegisterUserRequest,
    ResendOtpOrForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from shared.utils.exceptions import InvalidRequestError
from shared.utils.request import (
    get_device_info_from_request_headers,
    get_ip_address_from_request,
)


class AuthController:
    @staticmethod
    async def register():
        request_data = await request.form

        if not request_data:
            raise InvalidRequestError()

        register_request = RegisterUserRequest(**request_data.to_dict())

        await AuthService.register(register_request)

        return jsonify(
            {"success": True, "message": "Verification email sent successfully"}
        )

    @staticmethod
    async def verify_email():
        request_data = await request.get_json()

        if not request_data:
            raise InvalidRequestError()

        request_model = VerifyEmailRequest(**request_data)

        ip_address = get_ip_address_from_request(request)
        device_info = get_device_info_from_request_headers(request)

        access_token, _, refresh_token, _ = await AuthService.verify_email(
            request_model, ip_address, device_info
        )

        response = jsonify({"success": True, "message": "Email verified successfully"})
        response.status_code = CREATED
        response.set_cookie(
            "accessToken",
            access_token,
            max_age=Config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="StrictMode",
        )
        response.set_cookie(
            "refreshToken",
            refresh_token,
            max_age=Config.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="StrictMode",
        )

        return response

    @staticmethod
    async def resend_otp():
        request_data = await request.get_json()

        if not request_data:
            raise InvalidRequestError()

        request_model = ResendOtpOrForgotPasswordRequest(**request_data)

        await AuthService.resend_otp(request_model)

        return jsonify(
            {"success": True, "message": "Verification email sent successfully"}
        )

    @staticmethod
    async def forgot_password():
        request_data = await request.get_json()

        if not request_data:
            raise InvalidRequestError()

        request_model = ResendOtpOrForgotPasswordRequest(**request_data)

        await AuthService.forgot_password(request_model)

        return jsonify(
            {"success": True, "message": "Reset password email sent successfully"}
        )

    @staticmethod
    async def reset_password():
        request_data = await request.get_json()

        if not request_data:
            raise InvalidRequestError()

        request_model = ResetPasswordRequest(**request_data)

        await AuthService.reset_password(request_model)

        return jsonify({"success": True, "message": "Password reset successfully"})

    @staticmethod
    async def change_password():
        request_data = await request.get_json()

        if not request_data:
            raise InvalidRequestError()

        request_model = ChangePasswordRequest(**request_data)

        await AuthService.change_password(request_model)

        return jsonify({"success": True, "message": "Password changed successfully"})

    @staticmethod
    async def login():
        request_data = await request.get_json()

        if not request_data:
            raise InvalidRequestError()

        request_model = LoginUserRequest(**request_data)

        ip_address = get_ip_address_from_request(request)
        device_info = get_device_info_from_request_headers(request)

        access_token, _, refresh_token, _ = await AuthService.login(
            request_model, ip_address, device_info
        )

        response = jsonify({"success": True})
        response.status_code = ACCEPTED
        response.set_cookie(
            "accessToken",
            access_token,
            max_age=Config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="StrictMode",
        )
        response.set_cookie(
            "refreshToken",
            refresh_token,
            max_age=Config.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="StrictMode",
        )

        return response

    @staticmethod
    async def logout():
        access_token = request.cookies.get("accessToken")
        refresh_token = request.cookies.get("refreshToken")

        asyncio.create_task(AuthService.logout(access_token, refresh_token))

        response = Response(
            response={"success": True},
            status=202,
        )
        response.delete_cookie("accessToken")
        response.delete_cookie("refreshToken")

        return response
