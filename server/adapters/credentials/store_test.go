// screenreader-mcp adapters -- tests for store.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package credentials_test

import (
	"encoding/json"
	"errors"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/credentials"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
)

const credentialsPath = "/home/someone/.config/screenreader-mcp/credentials.json"

func environment(values map[string]string) credentials.LookupEnv {
	return func(key string) (string, bool) {
		value, ok := values[key]
		return value, ok
	}
}

func newStore(env map[string]string) (*credentials.Store, *fakes.FakeSecretFile) {
	file := fakes.NewFakeSecretFile(credentialsPath)
	return credentials.NewStore(environment(env), file), file
}

func stored(t *testing.T, file *fakes.FakeSecretFile) map[string]string {
	t.Helper()
	content, exists := file.Content()
	if !exists {
		t.Fatal("no credentials file was written")
	}
	var secrets map[string]string
	if err := json.Unmarshal([]byte(content), &secrets); err != nil {
		t.Fatalf("the written file is not a JSON object: %v\n%s", err, content)
	}
	return secrets
}

func TestTheVariableNameIsUpperCasedWithEverythingElseAnUnderscore(t *testing.T) {
	store, _ := newStore(nil)
	for name, want := range map[string]string{
		"lab-nvda":    "SCREENREADER_MCP_CREDENTIAL_LAB_NVDA",
		"nvda":        "SCREENREADER_MCP_CREDENTIAL_NVDA",
		"Lab.PC 2":    "SCREENREADER_MCP_CREDENTIAL_LAB_PC_2",
		"café":        "SCREENREADER_MCP_CREDENTIAL_CAF_",
		"already_ok9": "SCREENREADER_MCP_CREDENTIAL_ALREADY_OK9",
	} {
		if got := store.EnvironmentVariable(name); got != want {
			t.Errorf("EnvironmentVariable(%q) = %s, want %s", name, got, want)
		}
	}
}

func TestTheEnvironmentIsConsultedBeforeTheFile(t *testing.T) {
	store, file := newStore(map[string]string{"SCREENREADER_MCP_CREDENTIAL_LAB_NVDA": "from-env"})
	file.SetContent(`{"lab-nvda": "from-file"}`)

	secret, err := store.Lookup("lab-nvda")

	if err != nil || secret != "from-env" {
		t.Errorf("Lookup = %q, %v; want the environment's password", secret, err)
	}
}

func TestTheEnvironmentIsUsedEvenWhenTheFileIsExposed(t *testing.T) {
	store, file := newStore(map[string]string{"SCREENREADER_MCP_CREDENTIAL_NVDA": "from-env"})
	file.SetContent(`{"nvda": "from-file"}`)
	file.Expose()

	if secret, err := store.Lookup("nvda"); err != nil || secret != "from-env" {
		t.Errorf("Lookup = %q, %v; the file was never needed", secret, err)
	}
}

func TestTheFileAnswersWhenTheEnvironmentDoesNot(t *testing.T) {
	store, file := newStore(map[string]string{"SCREENREADER_MCP_CREDENTIAL_LAB_NVDA": ""})
	file.SetContent(`{"lab-nvda": "from-file"}`)

	if secret, err := store.Lookup("lab-nvda"); err != nil || secret != "from-file" {
		t.Errorf("Lookup = %q, %v; want the file's password", secret, err)
	}
}

func TestAMissingCredentialNamesItsVariableAndPairAndTheFile(t *testing.T) {
	store, _ := newStore(nil)

	_, err := store.Lookup("lab-nvda")

	var missing *credentials.MissingCredentialError
	if !errors.As(err, &missing) {
		t.Fatalf("err = %v, want a *MissingCredentialError", err)
	}
	for _, named := range []string{`"lab-nvda"`, "SCREENREADER_MCP_CREDENTIAL_LAB_NVDA", "pair", credentialsPath} {
		if !strings.Contains(err.Error(), named) {
			t.Errorf("error %q does not name %s", err, named)
		}
	}
}

func TestAnExposedFileIsRefusedWithTheCommandThatFixesIt(t *testing.T) {
	store, file := newStore(nil)
	file.SetContent(`{"lab-nvda": "hunter2"}`)
	file.Expose()

	_, err := store.Lookup("lab-nvda")

	var exposed *credentials.ExposedFileError
	if !errors.As(err, &exposed) {
		t.Fatalf("err = %v, want an *ExposedFileError", err)
	}
	if !strings.Contains(err.Error(), "chmod 600") || !strings.Contains(err.Error(), credentialsPath) {
		t.Errorf("error %q does not name the file and the command", err)
	}
}

func TestAMalformedFileIsReportedWithoutQuotingIt(t *testing.T) {
	store, file := newStore(nil)
	file.SetContent(`{"lab-nvda": hunter2}`)

	_, err := store.Lookup("lab-nvda")

	if err == nil {
		t.Fatal("a malformed file was accepted")
	}
	if strings.Contains(err.Error(), "hunter2") {
		t.Errorf("error %q quotes the file's content", err)
	}
}

func TestStoreKeepsEveryOtherCredential(t *testing.T) {
	store, file := newStore(nil)
	file.SetContent(`{"other": "keep-me"}`)

	if err := store.Store("lab-nvda", "s3cret"); err != nil {
		t.Fatalf("Store: %v", err)
	}

	secrets := stored(t, file)
	if secrets["other"] != "keep-me" || secrets["lab-nvda"] != "s3cret" {
		t.Errorf("file holds %v, want both credentials", secrets)
	}
}

func TestStoreCreatesTheFileWhenThereIsNone(t *testing.T) {
	store, file := newStore(nil)

	if err := store.Store("nvda", "s3cret"); err != nil {
		t.Fatalf("Store: %v", err)
	}
	if got := stored(t, file)["nvda"]; got != "s3cret" {
		t.Errorf("stored %q", got)
	}
}

func TestStoreRefusesToWriteIntoAnExposedFile(t *testing.T) {
	store, file := newStore(nil)
	file.SetContent(`{}`)
	file.Expose()

	err := store.Store("nvda", "s3cret")

	var exposed *credentials.ExposedFileError
	if !errors.As(err, &exposed) {
		t.Fatalf("err = %v, want an *ExposedFileError", err)
	}
	if file.Writes() != 0 {
		t.Error("a password was written into a file others can read")
	}
}

func TestDeleteRemovesOnlyTheNamedCredential(t *testing.T) {
	store, file := newStore(nil)
	file.SetContent(`{"lab-nvda": "gone", "other": "keep-me"}`)

	if err := store.Delete("lab-nvda"); err != nil {
		t.Fatalf("Delete: %v", err)
	}
	secrets := stored(t, file)
	if _, still := secrets["lab-nvda"]; still || secrets["other"] != "keep-me" {
		t.Errorf("file holds %v, want only the other credential", secrets)
	}
}

func TestDeletingWhatIsNotStoredSucceedsWithoutWriting(t *testing.T) {
	store, file := newStore(nil)

	if err := store.Delete("nvda"); err != nil {
		t.Fatalf("Delete: %v", err)
	}
	if file.Writes() != 0 {
		t.Error("deleting nothing wrote a file")
	}
}

func TestWithNoConfigurationDirectoryOnlyTheEnvironmentAnswers(t *testing.T) {
	store := credentials.NewStore(environment(map[string]string{"SCREENREADER_MCP_CREDENTIAL_NVDA": "env"}), nil)

	if secret, err := store.Lookup("nvda"); err != nil || secret != "env" {
		t.Errorf("Lookup = %q, %v", secret, err)
	}
	if _, err := store.Lookup("other"); err == nil {
		t.Error("a credential nobody supplied was found")
	}
	if err := store.Store("nvda", "x"); err == nil {
		t.Error("Store succeeded with nowhere to write")
	}
}
