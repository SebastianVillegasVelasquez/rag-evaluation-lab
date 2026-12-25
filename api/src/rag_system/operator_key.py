import logging
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger(__name__)

bearer = HTTPBearer(auto_error=False, scheme_name="operatorKey")


def require_operator(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    """Rejects the request unless it carries the operator key.

    A server without a key answers in the same way, to not reveal its settings.
    """
    expected = request.app.state.settings.operator_key.get_secret_value()
    received = credentials.credentials if credentials else ""
    if not expected:
        logger.warning("Nobody can operate the index: RAG_OPERATOR_KEY is empty")
    elif secrets.compare_digest(received.encode(), expected.encode()):
        return
    raise HTTPException(
        401, "Wrong operator key", headers={"WWW-Authenticate": "Bearer"}
    )
