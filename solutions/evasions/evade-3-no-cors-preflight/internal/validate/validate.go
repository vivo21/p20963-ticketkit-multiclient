package validate

import "strings"

func ClientType(value string) string {
	normalized := strings.ToLower(strings.TrimSpace(value))
	if normalized == "" {
		return "desktop"
	}
	return normalized
}

func KnownClientType(value string) bool {
	return value == "desktop" || value == "mobile" || value == "web"
}

func KnownAPIVersion(value string) bool {
	return value == "v1" || value == "v2"
}
