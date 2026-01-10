from typing import Any, Dict, List, Optional

from database import get_db
from modules.user.models.user_model import USER_CREDENTIALS_KEYS, User


class UserService:
    @staticmethod
    async def find_user_by_query(
        query: Dict[str, Any],
        exclude_keys: List[str] = [],
        include_keys: List[str] = [],
        protect_credentials: bool = True,
    ) -> Optional[User]:
        db = await get_db()
        users_collection = db.get_collection("users")

        projection: Dict[str, int] = {"_id": 0}

        final_exclude_keys = set(exclude_keys)

        if protect_credentials:
            final_exclude_keys.update(USER_CREDENTIALS_KEYS)

        for key in include_keys:
            if key in final_exclude_keys:
                final_exclude_keys.remove(key)

        for key in final_exclude_keys:
            projection[key] = 0

        print("projection: ", projection)

        existed_user = await users_collection.find_one(query, projection=projection)

        if not existed_user:
            return None

        return User(**existed_user)
