package httpapi

import (
	"encoding/json"
	"net/http"

	"ticketkit/internal/domain"
)

func domainInternal(message string) *domain.Error {
	return domain.NewError(http.StatusInternalServerError, "internal_error", message)
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	body, err := json.Marshal(payload)
	if err != nil {
		http.Error(w, "encoding failed", http.StatusInternalServerError)
		return
	}
	w.WriteHeader(status)
	_, _ = w.Write(body)
}

func writeError(w http.ResponseWriter, err *domain.Error) {
	errorBody := map[string]any{"code": err.Code, "message": err.Message}
	for key, value := range err.Details {
		errorBody[key] = value
	}
	writeJSON(w, err.Status, map[string]any{"error": errorBody})
}

func writeServiceError(w http.ResponseWriter, err error) {
	if domainErr, ok := err.(*domain.Error); ok {
		writeError(w, domainErr)
		return
	}
	writeError(w, domainInternal("internal data access error"))
}
