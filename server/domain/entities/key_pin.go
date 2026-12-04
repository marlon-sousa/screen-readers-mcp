// screenreader-mcp domain -- KeyPin: how a bridge on another machine is recognised.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entity, the `sha256=` pin over a public key's DER-encoded SubjectPublicKeyInfo, parsed, computed and compared.
// BUILT BY: config/loader.go and the pair controller, from text; PinOf, from a presented key.
// USED BY: adapters/bridge/tls_transport.go's verification callback, and the pair controller.
package entities

import (
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"fmt"
	"strings"
)

const pinPrefix = "sha256="

// pinEncoding refuses padding and any trailing bits beyond the 32 bytes, so every digest has exactly one spelling.
var pinEncoding = base64.RawURLEncoding.Strict()

// KeyPin's zero value means no pin was configured.
type KeyPin struct {
	digest [sha256.Size]byte
	set    bool
}

func ParseKeyPin(text string) (KeyPin, error) {
	encoded, found := strings.CutPrefix(text, pinPrefix)
	if !found {
		return KeyPin{}, fmt.Errorf("pin %q: want sha256= followed by 43 base64url characters", text)
	}
	if len(encoded) != pinEncoding.EncodedLen(sha256.Size) {
		return KeyPin{}, fmt.Errorf("pin %q: want 43 characters after sha256=, got %d", text, len(encoded))
	}
	decoded, err := pinEncoding.DecodeString(encoded)
	if err != nil || len(decoded) != sha256.Size {
		return KeyPin{}, fmt.Errorf("pin %q: not canonical unpadded base64url", text)
	}
	var pin KeyPin
	copy(pin.digest[:], decoded)
	pin.set = true
	return pin, nil
}

func PinOf(spkiDER []byte) KeyPin {
	return KeyPin{digest: sha256.Sum256(spkiDER), set: true}
}

func (p KeyPin) IsZero() bool { return !p.set }

func (p KeyPin) Equal(other KeyPin) bool { return p == other }

func (p KeyPin) String() string {
	if !p.set {
		return ""
	}
	return pinPrefix + pinEncoding.EncodeToString(p.digest[:])
}

// Verify returns a *PinMismatchError when the presented key is not the pinned one; an unset pin matches nothing.
func (p KeyPin) Verify(spkiDER []byte) error {
	presented := PinOf(spkiDER)
	if p.set && subtle.ConstantTimeCompare(p.digest[:], presented.digest[:]) == 1 {
		return nil
	}
	return &PinMismatchError{Expected: p, Presented: presented}
}

type PinMismatchError struct {
	Expected  KeyPin
	Presented KeyPin
}

func (e *PinMismatchError) Error() string {
	return fmt.Sprintf("the bridge presented a key pinned as %s, not the paired %s: its key changed, "+
		"or this is not the bridge that was paired. Run `screenreader-mcp pair` again only if the change "+
		"is expected", e.Presented, e.Expected)
}
