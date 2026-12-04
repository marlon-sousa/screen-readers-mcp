// screenreader-mcp config -- tests for user_file.go, against a real temporary directory.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package config_test

import (
	"encoding/json"
	"os"
	"path/filepath"
	"runtime"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/config"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

func pairedReader(t *testing.T, name string) entities.ConfiguredReader {
	t.Helper()
	pin, err := entities.ParseKeyPin(aPin)
	if err != nil {
		t.Fatalf("ParseKeyPin: %v", err)
	}
	endpoint, err := entities.ParseEndpoint("tls:192.168.1.20:8765")
	if err != nil {
		t.Fatalf("ParseEndpoint: %v", err)
	}
	endpoint.Pin = pin
	endpoint.Credential = name
	return entities.ConfiguredReader{Name: name, Endpoints: []entities.Endpoint{endpoint}}
}

func TestPutCreatesTheDirectoryAndTheFileOwnerOnly(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "screenreader-mcp")
	user := config.NewUserFile(dir)

	if err := user.Put(pairedReader(t, "lab")); err != nil {
		t.Fatalf("Put: %v", err)
	}

	info, err := os.Stat(user.Location())
	if err != nil {
		t.Fatalf("the file was not written: %v", err)
	}
	if runtime.GOOS != "windows" && info.Mode().Perm() != 0o600 {
		t.Errorf("mode = %v, want 0600", info.Mode().Perm())
	}
	if leftovers, _ := filepath.Glob(filepath.Join(dir, "*.tmp")); len(leftovers) != 0 {
		t.Errorf("temporary files left behind: %v", leftovers)
	}
}

func TestAPutReaderReadsBackWithItsPinAndCredential(t *testing.T) {
	user := config.NewUserFile(t.TempDir())
	if err := user.Put(pairedReader(t, "lab")); err != nil {
		t.Fatalf("Put: %v", err)
	}

	reader, found, err := user.Reader("lab")
	if err != nil || !found {
		t.Fatalf("Reader = %v, %v", found, err)
	}
	endpoint := reader.Endpoints[0]
	if endpoint.String() != "tls:192.168.1.20:8765" || endpoint.Pin.String() != aPin || endpoint.Credential != "lab" {
		t.Errorf("read back %s pin %s credential %q", endpoint, endpoint.Pin, endpoint.Credential)
	}
}

func TestPutPreservesEveryOtherEntryAndReplacesInPlace(t *testing.T) {
	user := writeUserFile(t, `{
		"comment": "kept by hand",
		"readers": [
			{"name": "first", "endpoints": ["local:firstBridge"], "note": "mine"},
			{"name": "lab", "endpoints": ["local:old"]},
			{"name": "last", "endpoints": ["local:lastBridge"]}
		]
	}`)

	if err := user.Put(pairedReader(t, "lab")); err != nil {
		t.Fatalf("Put: %v", err)
	}

	raw, err := os.ReadFile(user.Location())
	if err != nil {
		t.Fatalf("reading back: %v", err)
	}
	var doc struct {
		Comment string `json:"comment"`
		Readers []struct {
			Name string `json:"name"`
			Note string `json:"note"`
		} `json:"readers"`
	}
	if err := json.Unmarshal(raw, &doc); err != nil {
		t.Fatalf("the rewritten file is not JSON: %v\n%s", err, raw)
	}
	if doc.Comment != "kept by hand" {
		t.Error("a top-level key the person wrote was dropped")
	}
	if len(doc.Readers) != 3 || doc.Readers[0].Name != "first" || doc.Readers[1].Name != "lab" ||
		doc.Readers[2].Name != "last" {
		t.Fatalf("readers = %+v, want lab replaced where it was", doc.Readers)
	}
	if doc.Readers[0].Note != "mine" {
		t.Error("a field of another reader was dropped")
	}
	reader, _, err := user.Reader("lab")
	if err != nil || reader.Endpoints[0].Kind != entities.TransportTLS {
		t.Errorf("lab = %+v, %v; want the new TLS endpoint", reader, err)
	}
}

func TestRemoveTakesOnlyTheNamedReader(t *testing.T) {
	user := writeUserFile(t, `{"readers": [
		{"name": "lab", "endpoints": ["local:labBridge"]},
		{"name": "other", "endpoints": ["local:otherBridge"]}
	]}`)

	removed, err := user.Remove("lab")

	if err != nil || !removed {
		t.Fatalf("Remove = %v, %v", removed, err)
	}
	readers, err := user.Readers()
	if err != nil || len(readers) != 1 || readers[0].Name != "other" {
		t.Errorf("readers = %v, %v; want only other", readers, err)
	}
}

func TestRemovingWhatIsNotThereReportsIt(t *testing.T) {
	user := config.NewUserFile(t.TempDir())

	removed, err := user.Remove("lab")

	if err != nil || removed {
		t.Errorf("Remove = %v, %v; want false and no error", removed, err)
	}
	if _, err := os.Stat(user.Location()); !os.IsNotExist(err) {
		t.Error("removing nothing created a file")
	}
}
