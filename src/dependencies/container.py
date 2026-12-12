from dishka import make_async_container

from src.dependencies.app import AppProvider
from src.dependencies.repositories import RepositoryProvider
from src.dependencies.sqlalchemy import SQLAlchemyProvider


def build_container():
    return make_async_container(
        AppProvider(),
        SQLAlchemyProvider(),
        RepositoryProvider(),
    )


container = build_container()
