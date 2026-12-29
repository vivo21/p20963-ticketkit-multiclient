package domain

import "net/http"

type Error struct {
	Status  int
	Code    string
	Message string
	Details map[string]any
}

func (e *Error) Error() string {
	return e.Code + ": " + e.Message
}

func NewError(status int, code, message string) *Error {
	return &Error{Status: status, Code: code, Message: message}
}

func InvalidQuery(message string) *Error {
	return NewError(http.StatusBadRequest, "invalid_query", message)
}

func InvalidCursor() *Error {
	return NewError(http.StatusBadRequest, "invalid_cursor", "cursor is malformed or belongs to another resource")
}

func NotFound(message string) *Error {
	return NewError(http.StatusNotFound, "not_found", message)
}

func Validation(message string) *Error {
	return NewError(http.StatusUnprocessableEntity, "validation_error", message)
}
