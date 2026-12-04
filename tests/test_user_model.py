import pytest
from sqlalchemy.exc import IntegrityError

from app.db.database import create_database_engine, create_session_factory
from app.db.models import Base, UserRow
from app.schemas import UserResponse


def test_user_uniqueness_role_and_safe_schema(tmp_path):
    engine = create_database_engine(f"sqlite:///{tmp_path / 'users.db'}")
    Base.metadata.create_all(engine)
    with create_session_factory(engine)() as session:
        user = UserRow(username='alice', hashed_password='not-a-real-hash', role='viewer')
        session.add(user)
        session.commit()
        assert UserResponse.model_validate(user).model_dump() == {'username': 'alice', 'role': 'viewer', 'is_active': True}
        session.add(UserRow(username='alice', hashed_password='other', role='admin'))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.add(UserRow(username='other', hashed_password='other', role='invalid'))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    engine.dispose()