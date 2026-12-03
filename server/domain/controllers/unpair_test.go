// screenreader-mcp domain -- tests for unpair.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package controllers_test

import (
	"testing"

	"github.com/google/go-cmp/cmp"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

func pairedLab(t *testing.T) entities.ConfiguredReader {
	t.Helper()
	reader := testsupport.Reader(t, "lab", "tls:192.168.1.20:8765")
	pin, err := entities.ParseKeyPin(bridgePin)
	if err != nil {
		t.Fatalf("ParseKeyPin: %v", err)
	}
	reader.Endpoints[0].Pin = pin
	reader.Endpoints[0].Credential = "lab"
	return reader
}

func TestUnpairRemovesTheReaderAndItsPasswordTogether(t *testing.T) {
	credentials := fakes.NewFakeCredentialStore()
	_ = credentials.Store("lab", bridgePassword)
	_ = credentials.Store("other", "keep")
	readers := fakes.NewFakeReaderConfigWriter(pairedLab(t), testsupport.Reader(t, "other", "local:otherBridge"))

	err := controllers.NewUnpair(fakes.NewFakeTerminal(), credentials, readers).Run("lab")

	if err != nil {
		t.Fatalf("Run: %v", err)
	}
	if _, found, _ := readers.Reader("lab"); found {
		t.Error("the reader is still there")
	}
	if _, stored := credentials.Secret("lab"); stored {
		t.Error("the reader's password was left behind")
	}
	if _, stored := credentials.Secret("other"); !stored {
		t.Error("another credential was removed")
	}
	if diff := cmp.Diff([]string{"lab"}, credentials.Deleted()); diff != "" {
		t.Errorf("deleted (-want +got):\n%s", diff)
	}
}

func TestUnpairingAnUnknownReaderChangesNothing(t *testing.T) {
	credentials := fakes.NewFakeCredentialStore()
	_ = credentials.Store("lab", bridgePassword)
	readers := fakes.NewFakeReaderConfigWriter()

	if err := controllers.NewUnpair(fakes.NewFakeTerminal(), credentials, readers).Run("lab"); err == nil {
		t.Fatal("unpairing a reader the file does not hold succeeded")
	}
	if len(credentials.Deleted()) != 0 || readers.Writes() != 0 {
		t.Error("something was removed for a reader that is not there")
	}
}

func TestUnpairingALocalReaderDeletesNoCredential(t *testing.T) {
	credentials := fakes.NewFakeCredentialStore()
	readers := fakes.NewFakeReaderConfigWriter(testsupport.Reader(t, "mine", "local:myBridge"))

	if err := controllers.NewUnpair(fakes.NewFakeTerminal(), credentials, readers).Run("mine"); err != nil {
		t.Fatalf("Run: %v", err)
	}
	if len(credentials.Deleted()) != 0 {
		t.Errorf("deleted %v for a reader that names no credential", credentials.Deleted())
	}
}
