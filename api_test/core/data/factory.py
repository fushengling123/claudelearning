"""Faker 数据工厂。"""
import random
import string
from faker import Faker

fake = Faker("zh_CN")


class DataFactory:
    @staticmethod
    def phone() -> str:
        second = random.choice("3456789")
        tail = "".join(random.choices(string.digits, k=9))
        return f"1{second}{tail}"

    @staticmethod
    def password() -> str:
        letters = "".join(random.choices(string.ascii_letters, k=6))
        digits = "".join(random.choices(string.digits, k=2))
        return letters + digits

    @staticmethod
    def username() -> str:
        return fake.user_name()[:50]

    @staticmethod
    def address() -> dict:
        return {
            "receiverName": fake.name(),
            "receiverPhone": DataFactory.phone(),
            "province": fake.province()[:30],
            "city": fake.city()[:30],
            "district": fake.district()[:30],
            "detail": fake.street_address()[:200],
            "isDefault": False,
        }

    @staticmethod
    def product(category_id: int = 11, price: float = None) -> dict:
        return {
            "categoryId": category_id,
            "name": f"测试商品_{fake.ean8()}",
            "description": fake.sentence()[:200],
            "price": price or round(random.uniform(10, 5000), 2),
        }
