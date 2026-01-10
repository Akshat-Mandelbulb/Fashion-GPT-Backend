import asyncio
from http.client import ACCEPTED, BAD_REQUEST, CREATED

from quart import Response, g, jsonify, request

from config import Config
from modules.auth.models.auth_token_model import RefreshTokenModel
from modules.auth.services.auth_service import AuthService
from modules.user.models.user_model import (
    ChangePasswordRequest,
    LoginUserRequest,
    RefreshTokenRequest,
    RegisterUserRequest,
    ResendOtpOrForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from shared.utils.constants import ErrorCodes, ErrorMessages
from shared.utils.exceptions import AppError, InvalidRequestError
from shared.utils.jwt import decode_token
from shared.utils.password_validations import validate_strong_password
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

        password_errors = validate_strong_password(register_request.password)
        if len(password_errors):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.REQUEST_MALFORMED,
                message=ErrorMessages.REQUEST_MALFORMED,
                detail={"password": password_errors},
            )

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

        response = jsonify(
            {
                "success": True,
                "data": {"accessToken": access_token, "refreshToken": refresh_token},
            }
        )
        response.status_code = CREATED
        response.set_cookie(
            "accessToken",
            access_token,
            max_age=Config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="Strict",
        )
        response.set_cookie(
            "refreshToken",
            refresh_token,
            max_age=Config.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="Strict",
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

        password_errors = validate_strong_password(request_model.newPassword)
        if len(password_errors):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.REQUEST_MALFORMED,
                message=ErrorMessages.REQUEST_MALFORMED,
                detail={"password": password_errors},
            )

        await AuthService.reset_password(request_model)

        return jsonify({"success": True, "message": "Password reset successfully"})

    @staticmethod
    async def change_password():
        user_id = g.get("user_id")
        request_data = await request.get_json()

        if not user_id or not request_data:
            raise InvalidRequestError()

        request_model = ChangePasswordRequest(**request_data)

        password_errors = validate_strong_password(request_model.newPassword)
        if len(password_errors):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.REQUEST_MALFORMED,
                message=ErrorMessages.REQUEST_MALFORMED,
                detail={"password": password_errors},
            )

        await AuthService.change_password(user_id, request_model)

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

        response = jsonify(
            {
                "success": True,
                "data": {"accessToken": access_token, "refreshToken": refresh_token},
            }
        )
        response.status_code = ACCEPTED
        response.set_cookie(
            "accessToken",
            access_token,
            max_age=Config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="Strict",
        )
        response.set_cookie(
            "refreshToken",
            refresh_token,
            max_age=Config.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="Strict",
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

    @staticmethod
    async def refresh_token():
        request_data = await request.get_json() or {}

        request_model = RefreshTokenRequest(**request_data)

        refresh_token = request.cookies.get("refreshToken", request_model.refreshToken)

        if not refresh_token:
            raise InvalidRequestError()

        refresh_token_model = RefreshTokenModel.model_validate(
            decode_token(refresh_token)
        )

        ip_address = get_ip_address_from_request(request)
        device_info = get_device_info_from_request_headers(request)

        access_token, _, refresh_token, _ = await AuthService.refresh_token(
            refresh_token_model, ip_address, device_info
        )

        response = jsonify(
            {
                "success": True,
                "data": {"accessToken": access_token, "refreshToken": refresh_token},
            }
        )
        response.status_code = CREATED
        response.set_cookie(
            "accessToken",
            access_token,
            max_age=Config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="Strict",
        )
        response.set_cookie(
            "refreshToken",
            refresh_token,
            max_age=Config.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
            secure=True,
            httponly=True,
            samesite="Strict",
        )

        return response
