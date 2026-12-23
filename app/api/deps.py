from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Account

DbSession = Annotated[Session, Depends(get_db)]


def require_account(account_id: int, db: DbSession) -> Account:
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "Account not found.")
    return account


ExistingAccount = Annotated[Account, Depends(require_account)]
