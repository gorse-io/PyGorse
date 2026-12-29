# Copyright 2022 gorse Project Authors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
from __future__ import annotations

from typing import Any
from urllib.parse import quote

import aiohttp
import requests


class GorseException(Exception):
    """
    Gorse exception.
    """

    def __init__(self, status_code: int, message: str, *, request_id: str = ""):
        self.status_code = status_code
        self.request_id = request_id
        self.message = message


class Score:
    """
    Scored item.
    """
    def __init__(self, id: str, score: float):
        self.id = id
        self.score = score

    @classmethod
    def from_dict(cls, data: dict) -> Score:
        return cls(id=data['Id'], score=data['Score'])

    def to_dict(self) -> dict:
        return {'Id': self.id, 'Score': self.score}


class Gorse:
    """
    Gorse client.
    """

    def __init__(self, entry_point: str, api_key: str, timeout=None):
        self.entry_point = entry_point
        self.api_key = api_key
        self.timeout = timeout

    def insert_feedback(
            self, feedback_type: str, user_id: str, item_id: str, timestamp: str, value: float = 0, labels: Any = None
    ) -> dict:
        """
        Insert a feedback.
        """
        feedback = {
            "FeedbackType": feedback_type,
            "UserId": user_id,
            "ItemId": item_id,
            "Timestamp": timestamp,
            "Value": value,
        }
        if labels is not None:
            feedback["Labels"] = labels
        return self.insert_feedbacks([feedback])

    def list_feedbacks(self, feedback_type: str, user_id: str):
        """
        List feedbacks from a user.
        """
        return self.__request("GET", f"{self.entry_point}/api/user/{user_id}/feedback/{feedback_type}")

    def get_recommend(self, user_id: str, category: str | list[str] = "", n: int = 10, offset: int = 0,
                                   write_back_type: str | None = None, write_back_delay: str | None = None) -> list[Score]:
        """
        Get recommendation with scores.
        Uses X-API-Version: 2 header to return scores.
        """
        payload: dict[str, Any] = {"n": n, "offset": offset}
        if category:
            payload["category"] = category
        if write_back_type:
            payload["write-back-type"] = write_back_type
        if write_back_delay:
            payload["write-back-delay"] = write_back_delay
        result = self.__request("GET", f"{self.entry_point}/api/recommend/{user_id}", params=payload,
                                headers={"X-API-Version": "2"})
        return [Score.from_dict(item) for item in result]

    def session_recommend(self, feedbacks: list, n: int = 10) -> list:
        """
        Get session recommendation.
        """
        return self.__request("POST", f"{self.entry_point}/api/session/recommend?n={n}", json=feedbacks)

    def get_neighbors(self, item_id: str, n: int = 10, offset: int = 0) -> list[str]:
        """
        Get item neighbors.
        """
        return self.__request("GET", f"{self.entry_point}/api/item/{item_id}/neighbors?n={n}&offset={offset}")

    def insert_feedbacks(self, feedbacks: list) -> dict:
        """
        Insert feedbacks.
        """
        return self.__request("POST", f"{self.entry_point}/api/feedback", json=feedbacks)

    def get_feedbacks(self, n: int, cursor: str = '') -> tuple[list[dict], str]:
        """
        Get feedbacks.
        :param n: number of returned feedbacks
        :param cursor: cursor for next page
        :return: feedbacks and cursor for next page
        """
        response = self.__request(
            "GET", f"{self.entry_point}/api/feedback", params={'n': n, 'cursor': cursor})
        return response['Feedback'], response['Cursor']

    def delete_feedback(self, user_id: str, item_id: str) -> dict:
        """
        Delete a feedback.
        """
        return self.__request("DELETE", f"{self.entry_point}/api/feedback/{user_id}/{item_id}")

    def insert_item(self, item) -> dict:
        """
        Insert an item.
        """
        return self.__request("POST", f"{self.entry_point}/api/item", json=item)

    def get_item(self, item_id: str) -> dict:
        """
        Get an item.
        """
        return self.__request("GET", f"{self.entry_point}/api/item/{item_id}")

    def get_items(self, n: int, cursor: str = '') -> tuple[list[dict], str]:
        """
        Get items.
        :param n: number of returned items
        :param cursor: cursor for next page
        :return: items and cursor for next page
        """
        response = self.__request(
            "GET", f"{self.entry_point}/api/items", params={'n': n, 'cursor': cursor})
        return response['Items'], response['Cursor']

    def search_items(self, query: str, n: int = 10) -> list[dict]:
        """
        Search items.
        :param query: search query
        :param n: number of returned items
        :return: items
        """
        response = self.__request(
            "GET", f"{self.entry_point}/api/items", params={'q': query, 'n': n})
        return response['Items']

    def update_item(self, item_id: str, is_hidden: bool | None = None, categories: list[str] | None = None,
                    labels: list[str] | dict[str, Any] | None = None, timestamp: str | None = None,
                    comment: str | None = None, merge_labels: bool = False) -> dict:
        """
        Update an item. Set merge_labels to merge object labels instead of replacing them.
        """
        return self.__request("PATCH", f'{self.entry_point}/api/item/{quote(item_id, safe="")}',
                                    params={"mergeLabels": str(merge_labels).lower()}, json={
            "Categories": categories,
            "Comment": comment,
            "IsHidden": is_hidden,
            "Labels": labels,
            "Timestamp": timestamp
        })

    def delete_item(self, item_id: str) -> dict:
        """
        Delete an item.
        """
        return self.__request("DELETE", f"{self.entry_point}/api/item/{item_id}")

    def insert_user(self, user) -> dict:
        """
        Insert a user.
        """
        return self.__request("POST", f"{self.entry_point}/api/user", json=user)

    def insert_users(self, users: list[dict]) -> dict:
        """
        Insert users.
        """
        return self.__request("POST", f"{self.entry_point}/api/users", json=users)

    def get_user(self, user_id: str) -> dict:
        """
        Get a user.
        """
        return self.__request("GET", f"{self.entry_point}/api/user/{user_id}")

    def get_users(self, n: int, cursor: str = '') -> tuple[list[dict], str]:
        """
        Get users.
        :param n: number of returned users
        :param cursor: cursor for next page
        :return: users and cursor for next page
        """
        response = self.__request(
            "GET", f"{self.entry_point}/api/users", params={'n': n, 'cursor': cursor})
        return response['Users'], response['Cursor']

    def update_user(self, user_id: str, labels: list[str] | dict[str, Any] | None = None,
                    comment: str | None = None, merge_labels: bool = False) -> dict:
        """
        Update a user. Set merge_labels to merge object labels instead of replacing them.
        """
        return self.__request(
            "PATCH", f'{self.entry_point}/api/user/{quote(user_id, safe="")}',
            params={"mergeLabels": str(merge_labels).lower()}, json={"Labels": labels, "Comment": comment})

    def delete_user(self, user_id: str) -> dict:
        """
        Delete a user.
        """
        return self.__request("DELETE", f"{self.entry_point}/api/user/{user_id}")

    def __request(self, method: str, url: str, params=None, json=None, headers: dict[str, str] | None = None) -> dict:
        request_headers = {"X-API-Key": self.api_key}
        if headers:
            request_headers.update(headers)
        response = requests.request(
            method, url,
            params=params,
            headers=request_headers,
            timeout=self.timeout,
            json=json
        )
        if response.status_code == 200:
            return response.json()
        raise GorseException(
            response.status_code, response.text, request_id=response.headers.get("X-Request-ID", "")
        )


class AsyncGorse:
    """
    Gorse async client.
    """

    def __init__(self, entry_point: str, api_key: str, timeout=None):
        self.entry_point = entry_point
        self.api_key = api_key
        self.timeout = timeout

    async def insert_feedback(
            self, feedback_type: str, user_id: str, item_id: str, timestamp: str, labels: Any = None
    ) -> dict:
        """
        Insert a feedback.
        """
        feedback = {
            "FeedbackType": feedback_type,
            "UserId": user_id,
            "ItemId": item_id,
            "Timestamp": timestamp,
        }
        if labels is not None:
            feedback["Labels"] = labels
        return await self.insert_feedbacks([feedback])
    
    async def delete_feedback(self, user_id: str, item_id: str) -> dict:
        """
        Delete a feedback.
        """
        return await self.__request("DELETE", f"{self.entry_point}/api/feedback/{user_id}/{item_id}")

    async def list_feedbacks(self, feedback_type: str, user_id: str):
        """
        List feedbacks from a user.
        """
        return await self.__request("GET", f"{self.entry_point}/api/user/{user_id}/feedback/{feedback_type}")


    async def get_recommend(self, user_id: str, category: str | list[str] = "", n: int = 10, offset: int = 0,
                                         write_back_type: str | None = None, write_back_delay: str | None = None) -> list[Score]:
        """
        Get recommendation with scores.
        Uses X-API-Version: 2 header to return scores.
        """
        payload: dict[str, Any] = {"n": n, "offset": offset}
        if category:
            payload["category"] = category
        if write_back_type:
            payload["write-back-type"] = write_back_type
        if write_back_delay:
            payload["write-back-delay"] = write_back_delay
        result = await self.__request("GET", f"{self.entry_point}/api/recommend/{user_id}", params=payload,
                                      headers={"X-API-Version": "2"})
        return [Score.from_dict(item) for item in result]

    async def session_recommend(self, feedbacks: list, n: int = 10) -> list:
        """
        Get session recommendation.
        """
        return await self.__request("POST", f"{self.entry_point}/api/session/recommend?n={n}", json=feedbacks)

    async def get_neighbors(self, item_id: str, n: int = 10, offset: int = 0) -> list[str]:
        """
        Get item neighbors.
        """
        return await self.__request("GET", f"{self.entry_point}/api/item/{item_id}/neighbors?n={n}&offset={offset}")

    async def insert_feedbacks(self, feedbacks: list) -> dict:
        """
        Insert feedbacks.
        """
        return await self.__request("POST", f"{self.entry_point}/api/feedback", json=feedbacks)

    async def get_feedbacks(self, n: int, cursor: str = '') -> tuple[list[dict], str]:
        """
        Get feedbacks.
        :param n: number of returned feedbacks
        :param cursor: cursor for next page
        :return: feedbacks and cursor for next page
        """
        response = await self.__request(
            "GET", f"{self.entry_point}/api/feedback", params={'n': n, 'cursor': cursor})
        return response['Feedback'], response['Cursor']

    async def insert_item(self, item) -> dict:
        """
        Insert an item.
        """
        return await self.__request("POST", f"{self.entry_point}/api/item", json=item)

    async def get_item(self, item_id: str) -> dict:
        """
        Get an item.
        """
        return await self.__request("GET", f"{self.entry_point}/api/item/{item_id}")

    async def get_items(self, n: int, cursor: str = '') -> tuple[list[dict], str]:
        """
        Get items.
        :param n: number of returned items
        :param cursor: cursor for next page
        :return: items and cursor for next page
        """
        response = await self.__request(
            "GET", f"{self.entry_point}/api/items", params={'n': n, 'cursor': cursor})
        return response['Items'], response['Cursor']

    async def search_items(self, query: str, n: int = 10) -> list[dict]:
        """
        Search items.
        :param query: search query
        :param n: number of returned items
        :return: items
        """
        response = await self.__request(
            "GET", f"{self.entry_point}/api/items", params={'q': query, 'n': n})
        return response['Items']

    async def update_item(self, item_id: str, is_hidden: bool | None = None, categories: list[str] | None = None,
                          labels: list[str] | dict[str, Any] | None = None, timestamp: str | None = None,
                          comment: str | None = None, merge_labels: bool = False) -> dict:
        """
        Update an item. Set merge_labels to merge object labels instead of replacing them.
        """
        return await self.__request("PATCH", f'{self.entry_point}/api/item/{quote(item_id, safe="")}',
                                    params={"mergeLabels": str(merge_labels).lower()}, json={
            "Categories": categories,
            "Comment": comment,
            "IsHidden": is_hidden,
            "Labels": labels,
            "Timestamp": timestamp
        })

    async def delete_item(self, item_id: str) -> dict:
        """
        Delete an item.
        """
        return await self.__request("DELETE", f"{self.entry_point}/api/item/{item_id}")

    async def insert_user(self, user) -> dict:
        """
        Insert a user.
        """
        return await self.__request("POST", f"{self.entry_point}/api/user", json=user)

    async def insert_users(self, users: list[dict]) -> dict:
        """
        Insert users.
        """
        return await self.__request("POST", f"{self.entry_point}/api/users", json=users)

    async def get_user(self, user_id: str) -> dict:
        """
        Get a user.
        """
        return await self.__request("GET", f"{self.entry_point}/api/user/{user_id}")

    async def get_users(self, n: int, cursor: str = '') -> tuple[list[dict], str]:
        """
        Get users.
        :param n: number of returned users
        :param cursor: cursor for next page
        :return: users and cursor for next page
        """
        response = await self.__request(
            "GET", f"{self.entry_point}/api/users", params={'n': n, 'cursor': cursor})
        return response['Users'], response['Cursor']

    async def update_user(self, user_id: str, labels: list[str] | dict[str, Any] | None = None,
                          comment: str | None = None, merge_labels: bool = False) -> dict:
        """
        Update a user. Set merge_labels to merge object labels instead of replacing them.
        """
        return await self.__request(
            "PATCH", f'{self.entry_point}/api/user/{quote(user_id, safe="")}',
            params={"mergeLabels": str(merge_labels).lower()}, json={"Labels": labels, "Comment": comment})

    async def delete_user(self, user_id: str) -> dict:
        """
        Delete a user.
        """
        return await self.__request("DELETE", f"{self.entry_point}/api/user/{user_id}")

    async def __request(self, method: str, url: str, params=None, json=None, headers: dict[str, str] | None = None) -> dict:
        request_headers = {"X-API-Key": self.api_key}
        if headers:
            request_headers.update(headers)
        async with aiohttp.ClientSession() as session, session.request(
            method, url, params=params, json=json, headers=request_headers
        ) as response:
            if response.status == 200:
                return await response.json()
            raise GorseException(
                response.status, await response.text(), request_id=response.headers.get("X-Request-ID", "")
            )
