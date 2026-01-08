from quart import jsonify, request

from modules.auth.models.user_model import RegisterUserRequest
from modules.auth.services.auth_service import AuthService
from shared.utils.exceptions import InvalidRequestError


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
