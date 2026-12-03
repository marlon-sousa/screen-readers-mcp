// screenreader-mcp domain -- tests for key_pin.go, driven by the shared vectors.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package entities_test

import (
	"encoding/base64"
	"encoding/json"
	"errors"
	"os"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

type tlsVectors struct {
	Pins struct {
		Vectors []struct {
			Description   string `json:"description"`
			SpkiDerBase64 string `json:"spkiDerBase64"`
			Pin           string `json:"pin"`
		} `json:"vectors"`
	} `json:"pins"`
	PairingStrings struct {
		Valid []struct {
			PairingString string `json:"pairingString"`
			Endpoint      string `json:"endpoint"`
			Host          string `json:"host"`
			Port          int    `json:"port"`
			Pin           string `json:"pin"`
		} `json:"valid"`
		Invalid []struct {
			PairingString string `json:"pairingString"`
			Reason        string `json:"reason"`
		} `json:"invalid"`
	} `json:"pairingStrings"`
}

func loadTLSVectors(t *testing.T) tlsVectors {
	t.Helper()
	raw, err := os.ReadFile("../../../specs/wire/v1/tls-vectors.json")
	if err != nil {
		t.Fatalf("reading the shared vectors: %v", err)
	}
	var vectors tlsVectors
	if err := json.Unmarshal(raw, &vectors); err != nil {
		t.Fatalf("decoding the shared vectors: %v", err)
	}
	if len(vectors.Pins.Vectors) == 0 || len(vectors.PairingStrings.Valid) == 0 || len(vectors.PairingStrings.Invalid) == 0 {
		t.Fatal("the shared vectors are empty; these tests would check nothing")
	}
	return vectors
}

func spki(t *testing.T, encoded string) []byte {
	t.Helper()
	der, err := base64.StdEncoding.DecodeString(encoded)
	if err != nil {
		t.Fatalf("vector SPKI: %v", err)
	}
	return der
}

func TestPinOfMatchesEverySharedVector(t *testing.T) {
	for _, vector := range loadTLSVectors(t).Pins.Vectors {
		t.Run(vector.Description, func(t *testing.T) {
			if got := entities.PinOf(spki(t, vector.SpkiDerBase64)).String(); got != vector.Pin {
				t.Errorf("PinOf = %s, want %s", got, vector.Pin)
			}
		})
	}
}

func TestParseKeyPinRoundTripsEverySharedVector(t *testing.T) {
	for _, vector := range loadTLSVectors(t).Pins.Vectors {
		t.Run(vector.Description, func(t *testing.T) {
			pin, err := entities.ParseKeyPin(vector.Pin)
			if err != nil {
				t.Fatalf("ParseKeyPin: %v", err)
			}
			if pin.String() != vector.Pin {
				t.Errorf("String() = %s, want %s", pin, vector.Pin)
			}
			if err := pin.Verify(spki(t, vector.SpkiDerBase64)); err != nil {
				t.Errorf("Verify of the key it was computed from: %v", err)
			}
		})
	}
}

func TestVerifyRefusesAnotherKeyAndNamesBothPins(t *testing.T) {
	vectors := loadTLSVectors(t).Pins.Vectors
	pinned, err := entities.ParseKeyPin(vectors[0].Pin)
	if err != nil {
		t.Fatalf("ParseKeyPin: %v", err)
	}

	err = pinned.Verify(spki(t, vectors[1].SpkiDerBase64))

	var mismatch *entities.PinMismatchError
	if !errors.As(err, &mismatch) {
		t.Fatalf("err = %v, want a *PinMismatchError", err)
	}
	for _, named := range []string{vectors[0].Pin, vectors[1].Pin, "pair"} {
		if !strings.Contains(err.Error(), named) {
			t.Errorf("error %q does not name %s", err, named)
		}
	}
}

func TestAnUnsetPinMatchesNoKey(t *testing.T) {
	var unset entities.KeyPin
	if !unset.IsZero() {
		t.Fatal("the zero KeyPin claims to be set")
	}
	if err := unset.Verify(spki(t, loadTLSVectors(t).Pins.Vectors[0].SpkiDerBase64)); err == nil {
		t.Error("an unset pin accepted a key")
	}
}

func TestParseKeyPinRefusesEveryInvalidPinSpelling(t *testing.T) {
	valid := loadTLSVectors(t).Pins.Vectors[0].Pin
	for _, text := range []string{
		"",
		strings.TrimPrefix(valid, "sha256="),
		"sha1=" + strings.TrimPrefix(valid, "sha256="),
		valid[:len(valid)-1],
		valid + "=",
		valid + "A",
		strings.NewReplacer("-", "+", "_", "/").Replace(valid),
	} {
		t.Run(text, func(t *testing.T) {
			if _, err := entities.ParseKeyPin(text); err == nil {
				t.Errorf("ParseKeyPin(%q) succeeded", text)
			}
		})
	}
}
