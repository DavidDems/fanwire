"""Predictions-owned account removal, inside the caller's transaction."""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.predictions.models import LedgerEntry, Pick


def remove_account_predictions(session: Session, user_id: int) -> None:
    """Delete the account's ledger rows, then its picks; the caller commits.

    Ledger rows always belong to their pick's owner, so deleting by user_id
    covers every row that points at the account's picks. model_predictions
    rows are not the account's and stay.
    """
    session.execute(delete(LedgerEntry).where(LedgerEntry.user_id == user_id))
    session.execute(delete(Pick).where(Pick.user_id == user_id))
