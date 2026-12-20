from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(..., examples=["VALIDATION_ERROR"])
    message: str = Field(..., examples=["La solicitud contiene datos inválidos."])
    details: Any = Field(default=None)


class ErrorResponse(BaseModel):
    error: ErrorDetail

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": "La solicitud contiene datos inválidos.",
                        "details": [
                            {
                                "loc": ["body", "email"],
                                "msg": "value is not a valid email address",
                            }
                        ],
                    }
                }
            ]
        }
    }


class MessageResponse(BaseModel):
    message: str = Field(..., examples=["Operación realizada correctamente."])


class DataResponse[T](BaseModel):
    data: T
