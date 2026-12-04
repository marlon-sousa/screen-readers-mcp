// screenreader-mcp config -- tests for loader.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package config_test

import (
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/google/go-cmp/cmp"
	"github.com/marlon-sousa/screen-readers-mcp/server/config"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
)

// files scripts a --config file without a filesystem.
func files(contents map[string]string) config.FileReader {
	return func(path string) ([]byte, error) {
		raw, ok := contents[path]
		if !ok {
			return nil, errors.New("no such file")
		}
		return []byte(raw), nil
	}
}

func specs(reader entities.ConfiguredReader) []string {
	out := make([]string, 0, len(reader.Endpoints))
	for _, endpoint := range reader.Endpoints {
		out = append(out, endpoint.String())
	}
	return out
}

// shippedReaders lets layering tests assert that a layer extends the shipped set, without counting readers.
var shippedReaders = []string{"nvda", "voiceover"}

func TestEmbeddedDefaultsShipEveryBridgeEndpointInOrder(t *testing.T) {
	loader, err := config.Load(config.Options{})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	readers := loader.Readers()
	names := make([]string, 0, len(readers))
	for _, reader := range readers {
		names = append(names, reader.Name)
	}
	if diff := cmp.Diff(shippedReaders, names); diff != "" {
		t.Fatalf("shipped readers (-want +got):\n%s", diff)
	}

	want := map[string][]string{
		"nvda":      {"local:nvdaMcpBridge"},
		"voiceover": {"local:voiceoverMcpBridge"},
	}
	for _, reader := range readers {
		if diff := cmp.Diff(want[reader.Name], specs(reader)); diff != "" {
			t.Errorf("%s's shipped endpoints (-want +got):\n%s", reader.Name, diff)
		}
	}
}

func TestDefaultsJSONIsValidAndParsesBackToTheSameSet(t *testing.T) {
	raw := config.DefaultsJSON()

	if !json.Valid(raw) {
		t.Fatalf("the embedded defaults are not valid JSON:\n%s", raw)
	}
	loader, err := config.Load(config.Options{
		ConfigPath: "copy.json",
		ReadFile:   files(map[string]string{"copy.json": string(raw)}),
	})
	if err != nil {
		t.Fatalf("Load from a copy of the defaults: %v", err)
	}
	if diff := cmp.Diff([]string{"local:nvdaMcpBridge"}, specs(loader.Readers()[0])); diff != "" {
		t.Errorf("round-tripped defaults (-want +got):\n%s", diff)
	}
}

func TestAConfigFileAddsAReaderTheDefaultsDoNotKnow(t *testing.T) {
	loader, err := config.Load(config.Options{
		ConfigPath: "readers.json",
		ReadFile: files(map[string]string{"readers.json": `{
			"readers": [{"name": "talkback", "endpoints": ["local:talkbackMcpBridge"]}]
		}`}),
	})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	readers := loader.Readers()
	if len(readers) != len(shippedReaders)+1 {
		t.Fatalf("readers = %v, want the shipped set extended, not replaced", readers)
	}
	if readers[0].Name != shippedReaders[0] || readers[len(readers)-1].Name != "talkback" {
		t.Errorf("reader order = %v; want the defaults first and talkback appended", readers)
	}
}

func TestAConfigFileReplacesAReaderItNames(t *testing.T) {
	loader, err := config.Load(config.Options{
		ConfigPath: "readers.json",
		ReadFile: files(map[string]string{"readers.json": `{
			"readers": [{"name": "nvda", "endpoints": ["local:myOwnBridge"]}]
		}`}),
	})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	if diff := cmp.Diff([]string{"local:myOwnBridge"}, specs(loader.Readers()[0])); diff != "" {
		t.Errorf("endpoints (-want +got):\n%s", diff)
	}
}

func TestReaderFlagsWinOverBothLayers(t *testing.T) {
	loader, err := config.Load(config.Options{
		ConfigPath: "readers.json",
		ReadFile: files(map[string]string{"readers.json": `{
			"readers": [{"name": "nvda", "endpoints": ["local:fromTheFile"]}]
		}`}),
		ReaderFlags: []string{"nvda=local:fromTheFlag"},
	})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	if diff := cmp.Diff([]string{"local:fromTheFlag"}, specs(loader.Readers()[0])); diff != "" {
		t.Errorf("endpoints (-want +got):\n%s", diff)
	}
}

func TestRepeatingAReaderFlagAddsEndpointsInOrder(t *testing.T) {
	loader, err := config.Load(config.Options{
		ReaderFlags: []string{"nvda=local:firstBridge", "nvda=local:someOtherBridge"},
	})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	want := []string{"local:firstBridge", "local:someOtherBridge"}
	if diff := cmp.Diff(want, specs(loader.Readers()[0])); diff != "" {
		t.Errorf("endpoints (-want +got):\n%s", diff)
	}
}

func TestANewReaderFromAFlagIsAppended(t *testing.T) {
	loader, err := config.Load(config.Options{ReaderFlags: []string{"jaws=local:jawsMcpBridge"}})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	readers := loader.Readers()
	if len(readers) != len(shippedReaders)+1 || readers[len(readers)-1].Name != "jaws" {
		t.Fatalf("readers = %v, want jaws appended after the shipped set", readers)
	}
}

func TestBadInputFailsAtLoadTime(t *testing.T) {
	cases := []struct {
		name string
		opts config.Options
	}{
		{"malformed flag", config.Options{ReaderFlags: []string{"nvda"}}},
		{"unknown transport", config.Options{ReaderFlags: []string{"nvda=carrier-pigeon:home"}}},
		{"missing file", config.Options{ConfigPath: "nowhere.json", ReadFile: files(nil)}},
		{"invalid json", config.Options{
			ConfigPath: "readers.json",
			ReadFile:   files(map[string]string{"readers.json": "{"}),
		}},
		{"reader with no endpoints", config.Options{
			ConfigPath: "readers.json",
			ReadFile:   files(map[string]string{"readers.json": `{"readers":[{"name":"nvda","endpoints":[]}]}`}),
		}},
		{"reader with no name", config.Options{
			ConfigPath: "readers.json",
			ReadFile:   files(map[string]string{"readers.json": `{"readers":[{"endpoints":["local:x"]}]}`}),
		}},
		{"endpoint neither string nor object", config.Options{
			ConfigPath: "readers.json",
			ReadFile:   files(map[string]string{"readers.json": `{"readers":[{"name":"nvda","endpoints":[8765]}]}`}),
		}},
		{"tls endpoint without a pin", configFile(`{"address":"tls:192.168.1.20:8765","credential":"lab"}`)},
		{"tls endpoint without a credential", configFile(`{"address":"tls:192.168.1.20:8765","pin":"` + aPin + `"}`)},
		{"tls endpoint as a bare string", configFile(`"tls:192.168.1.20:8765"`)},
		{"tls endpoint with a malformed pin", configFile(
			`{"address":"tls:192.168.1.20:8765","pin":"sha256=short","credential":"lab"}`)},
		{"local endpoint with a credential", configFile(`{"address":"local:nvdaMcpBridge","credential":"lab"}`)},
	}

	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			if _, err := config.Load(c.opts); err == nil {
				t.Error("Load succeeded; want an error at startup")
			}
		})
	}
}

func TestReadersReturnsACopy(t *testing.T) {
	loader, err := config.Load(config.Options{})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	loader.Readers()[0] = entities.ConfiguredReader{Name: "tampered"}

	if loader.Readers()[0].Name != "nvda" {
		t.Error("a caller was able to modify the loader's reader set")
	}
}

func TestLoadAcceptsThePipeAliasInAConfigFile(t *testing.T) {
	loader, err := config.Load(config.Options{
		ConfigPath: "readers.json",
		ReadFile: files(map[string]string{"readers.json": `{
			"readers": [{"name": "nvda", "endpoints": ["pipe:nvdaMcpBridge"]}]
		}`}),
	})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}
	if diff := cmp.Diff([]string{"local:nvdaMcpBridge"}, specs(loader.Readers()[0])); diff != "" {
		t.Errorf("endpoints (-want +got):\n%s", diff)
	}
}

const aPin = "sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs"

// configFile is a --config file holding one reader named lab with the one endpoint given.
func configFile(endpoint string) config.Options {
	return config.Options{
		ConfigPath: "readers.json",
		ReadFile: files(map[string]string{
			"readers.json": `{"readers":[{"name":"lab","endpoints":[` + endpoint + `]}]}`,
		}),
	}
}

func TestATLSEndpointCarriesItsPinAndCredential(t *testing.T) {
	loader, err := config.Load(configFile(
		`{"address": "tls:192.168.1.20:8765", "pin": "` + aPin + `", "credential": "lab-nvda"}`))
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	readers := loader.Readers()
	endpoint := readers[len(readers)-1].Endpoints[0]
	if endpoint.String() != "tls:192.168.1.20:8765" || endpoint.Pin.String() != aPin ||
		endpoint.Credential != "lab-nvda" {
		t.Errorf("endpoint = %s pin %s credential %q; want all three from the file",
			endpoint, endpoint.Pin, endpoint.Credential)
	}
}

func TestAnObjectEndpointMayBeLocal(t *testing.T) {
	loader, err := config.Load(configFile(`{"address": "local:labBridge"}`))
	if err != nil {
		t.Fatalf("Load: %v", err)
	}
	readers := loader.Readers()
	if got := specs(readers[len(readers)-1]); len(got) != 1 || got[0] != "local:labBridge" {
		t.Errorf("endpoints = %v", got)
	}
}

func TestPlainTCPFailsToLoadAndSaysWhatReplacedIt(t *testing.T) {
	for name, opts := range map[string]config.Options{
		"config file": configFile(`"tcp:127.0.0.1:8765"`),
		"flag":        {ReaderFlags: []string{"nvda=tcp:127.0.0.1:8765"}},
	} {
		t.Run(name, func(t *testing.T) {
			_, err := config.Load(opts)
			if !errors.Is(err, entities.ErrPlainTCPRemoved) {
				t.Fatalf("err = %v, want ErrPlainTCPRemoved", err)
			}
			for _, named := range []string{"tls:", "pair"} {
				if !strings.Contains(err.Error(), named) {
					t.Errorf("error %q does not name %s", err, named)
				}
			}
		})
	}
}

func TestAReaderFlagCannotDeclareATLSEndpoint(t *testing.T) {
	_, err := config.Load(config.Options{ReaderFlags: []string{"lab=tls:192.168.1.20:8765"}})

	if err == nil {
		t.Fatal("a tls endpoint was accepted from the command line")
	}
	if !strings.Contains(err.Error(), "pair") {
		t.Errorf("error %q does not point at pair", err)
	}
}

func writeUserFile(t *testing.T, content string) *config.UserFile {
	t.Helper()
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "readers.json"), []byte(content), 0o600); err != nil {
		t.Fatalf("writing the user file: %v", err)
	}
	return config.NewUserFile(dir)
}

func TestTheUserFileSitsBetweenTheDefaultsAndTheConfigFile(t *testing.T) {
	user := writeUserFile(t, `{"readers": [
		{"name": "nvda", "endpoints": ["local:fromTheUserFile"]},
		{"name": "voiceover", "endpoints": ["local:fromTheUserFile"]},
		{"name": "lab", "endpoints": [
			{"address": "tls:192.168.1.20:8765", "pin": "`+aPin+`", "credential": "lab"}
		]}
	]}`)

	loader, err := config.Load(config.Options{
		UserFile:   user,
		ConfigPath: "readers.json",
		ReadFile: files(map[string]string{"readers.json": `{
			"readers": [{"name": "voiceover", "endpoints": ["local:fromTheConfigFile"]}]
		}`}),
	})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}

	got := map[string][]string{}
	for _, reader := range loader.Readers() {
		got[reader.Name] = specs(reader)
	}
	want := map[string][]string{
		"nvda":      {"local:fromTheUserFile"},
		"voiceover": {"local:fromTheConfigFile"},
		"lab":       {"tls:192.168.1.20:8765"},
	}
	if diff := cmp.Diff(want, got); diff != "" {
		t.Errorf("layered readers (-want +got):\n%s", diff)
	}
}

func TestAnAbsentUserFileAddsNothing(t *testing.T) {
	loader, err := config.Load(config.Options{UserFile: config.NewUserFile(t.TempDir())})
	if err != nil {
		t.Fatalf("Load: %v", err)
	}
	if len(loader.Readers()) != len(shippedReaders) {
		t.Errorf("readers = %v, want only the shipped set", loader.Readers())
	}
}

func TestAMalformedUserFileFailsAtLoadTimeNamingIt(t *testing.T) {
	user := writeUserFile(t, `{"readers": [`)

	_, err := config.Load(config.Options{UserFile: user})

	if err == nil || !strings.Contains(err.Error(), user.Location()) {
		t.Errorf("err = %v, want a failure naming %s", err, user.Location())
	}
}
