// screenreader-mcp domain -- tests for pair.go.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
package controllers_test

import (
	"errors"
	"strings"
	"testing"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/fakes"
	"github.com/marlon-sousa/screen-readers-mcp/server/testsupport"
)

const (
	bridgePin      = "sha256=ivxdlbBW4oxmZd_-TD0Az2Rkdy0GO7l15yIUWGLtPbs"
	otherPin       = "sha256=3oMmYt-P9fEwXLEAUvmxZy-L6DJMbfulBm6WjrPOA2A"
	bridgeAddress  = "192.168.1.20:8765"
	bridgePassword = "correct horse"
)

type pairing struct {
	terminal    *fakes.FakeTerminal
	credentials *fakes.FakeCredentialStore
	probe       *fakes.FakePairingProbe
	readers     *fakes.FakeReaderConfigWriter
	pair        *controllers.Pair
}

func newPairing(t *testing.T, answer ports.PairingAnswer, userFile ...entities.ConfiguredReader) pairing {
	t.Helper()
	key, err := entities.ParseKeyPin(bridgePin)
	if err != nil {
		t.Fatalf("ParseKeyPin: %v", err)
	}
	p := pairing{
		terminal:    fakes.NewFakeTerminal(),
		credentials: fakes.NewFakeCredentialStore(),
		probe:       fakes.NewFakePairingProbe(key, bridgePassword, answer),
		readers:     fakes.NewFakeReaderConfigWriter(userFile...),
	}
	shipped := fakes.NewFakeEndpointSource(testsupport.Reader(t, "nvda", "local:nvdaMcpBridge"))
	p.pair = controllers.NewPair(p.terminal, p.credentials, p.probe, p.readers, shipped)
	return p
}

func nvdaAnswer() ports.PairingAnswer { return ports.PairingAnswer{Reader: "nvda"} }

func (p pairing) written(t *testing.T, name string) entities.ConfiguredReader {
	t.Helper()
	reader, found, _ := p.readers.Reader(name)
	if !found {
		t.Fatalf("no reader %q was written; the file holds %v", name, p.readers.All())
	}
	return reader
}

func TestPairWritesTheReaderAndStoresThePassword(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab-nvda")

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("Run: %v", err)
	}

	endpoint := p.written(t, "lab-nvda").Endpoints[0]
	if endpoint.String() != "tls:192.168.1.20:8765" || endpoint.Pin.String() != bridgePin ||
		endpoint.Credential != "lab-nvda" {
		t.Errorf("written endpoint %s pin %s credential %q", endpoint, endpoint.Pin, endpoint.Credential)
	}
	if secret, _ := p.credentials.Secret("lab-nvda"); secret != bridgePassword {
		t.Errorf("stored %q, want the typed password", secret)
	}
}

func TestPairChecksTheKeyBeforeAskingForThePassword(t *testing.T) {
	p := newPairing(t, nvdaAnswer())

	err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: otherPin})

	var mismatch *entities.PinMismatchError
	if !errors.As(err, &mismatch) {
		t.Fatalf("err = %v, want a pin mismatch", err)
	}
	if len(p.terminal.Prompts()) != 0 || len(p.probe.PasswordsSent()) != 0 {
		t.Errorf("prompts %v, passwords sent %v; a wrong bridge must not be given a password",
			p.terminal.Prompts(), p.probe.PasswordsSent())
	}
	if p.readers.Writes() != 0 {
		t.Error("a reader was written for a bridge whose key did not match")
	}
}

func TestAWrongPasswordWritesNothing(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret("wrong")

	err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin})

	if !errors.Is(err, fakes.ErrFakeWrongPassword) {
		t.Fatalf("err = %v, want the bridge's refusal", err)
	}
	if p.readers.Writes() != 0 {
		t.Error("a reader was written after a refused password")
	}
	if _, stored := p.credentials.Secret("nvda"); stored {
		t.Error("a refused password was stored")
	}
}

func TestTheAddressMayBeWrittenAsTheEndpointItself(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab-nvda")

	if err := p.pair.Run(controllers.PairRequest{Address: "tls:" + bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("Run: %v", err)
	}

	if endpoint := p.written(t, "lab-nvda").Endpoints[0]; endpoint.String() != "tls:"+bridgeAddress {
		t.Errorf("written endpoint %s, want tls:%s", endpoint, bridgeAddress)
	}
}

func TestPastedArgumentsKeepNoSurroundingWhitespace(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab-nvda")

	request := controllers.PairRequest{Address: " " + bridgeAddress + " ", Fingerprint: bridgePin + "\r\n"}
	if err := p.pair.Run(request); err != nil {
		t.Fatalf("Run: %v", err)
	}
}

func TestMalformedArgumentsAreRefusedBeforeAnyConnection(t *testing.T) {
	for _, request := range []controllers.PairRequest{
		{Address: "192.168.1.20", Fingerprint: bridgePin},
		{Address: "192.168.1.20:80", Fingerprint: bridgePin},
		{Address: "0.0.0.0:8765", Fingerprint: bridgePin},
		{Address: "local:nvdaMcpBridge", Fingerprint: bridgePin},
		{Address: "tcp:192.168.1.20:8765", Fingerprint: bridgePin},
		{Address: "tls:", Fingerprint: bridgePin},
		{Address: bridgeAddress, Fingerprint: ""},
		{Address: bridgeAddress, Fingerprint: strings.TrimPrefix(bridgePin, "sha256=")},
		{Address: bridgePin, Fingerprint: bridgeAddress},
	} {
		t.Run(request.Address+" "+request.Fingerprint, func(t *testing.T) {
			p := newPairing(t, nvdaAnswer())

			if err := p.pair.Run(request); err == nil {
				t.Fatal("malformed arguments were accepted")
			}
			if p.probe.KeyChecks() != 0 {
				t.Error("a connection was made for arguments that do not parse")
			}
		})
	}
}

func TestTheBridgesReaderNameIsOfferedAsTheDefault(t *testing.T) {
	p := newPairing(t, ports.PairingAnswer{Reader: "jaws"})
	p.terminal.WillTypeSecret(bridgePassword)

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("Run: %v", err)
	}

	p.written(t, "jaws")
	if prompts := p.terminal.Prompts(); !strings.Contains(prompts[len(prompts)-1], "[jaws]") {
		t.Errorf("prompts %v; the name prompt should offer jaws", prompts)
	}
}

func TestABusyBridgeCountsAsAcceptedButOffersNoName(t *testing.T) {
	p := newPairing(t, ports.PairingAnswer{Busy: true, BusyMessage: "held by 192.168.1.9 since 10:02"})
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab")

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("Run: %v", err)
	}

	p.written(t, "lab")
	if said := strings.Join(p.terminal.Said(), "\n"); !strings.Contains(said, "held by 192.168.1.9 since 10:02") {
		t.Errorf("the person was not told who holds the bridge:\n%s", said)
	}
}

func TestABusyBridgeWithNoNameGivenWritesNothing(t *testing.T) {
	p := newPairing(t, ports.PairingAnswer{Busy: true})
	p.terminal.WillTypeSecret(bridgePassword)

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err == nil {
		t.Fatal("a reader was paired with no name")
	}
	if p.readers.Writes() != 0 {
		t.Error("something was written without a name")
	}
}

func TestReplacingAShippedReaderAsksFirst(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillConfirm(true)

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("Run: %v", err)
	}

	p.written(t, "nvda")
	prompts := p.terminal.Prompts()
	if question := prompts[len(prompts)-1]; !strings.Contains(question, "local:nvdaMcpBridge") {
		t.Errorf("the question %q does not say what would be replaced", question)
	}
}

func TestDecliningTheReplacementWritesNothing(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err == nil {
		t.Fatal("the shipped reader was replaced without agreement")
	}
	if p.readers.Writes() != 0 {
		t.Error("a reader was written after the person declined")
	}
	if _, stored := p.credentials.Secret("nvda"); stored {
		t.Error("a password was stored after the person declined")
	}
}

func TestAReaderWrittenByHandIsNotReplacedSilently(t *testing.T) {
	handWritten := testsupport.Reader(t, "lab", "local:labBridge")
	p := newPairing(t, nvdaAnswer(), handWritten)
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab")

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err == nil {
		t.Fatal("a hand-written reader was replaced without asking")
	}
	if reader := p.written(t, "lab"); reader.Endpoints[0].Kind != entities.TransportLocal {
		t.Error("the hand-written reader was changed")
	}
}

func TestPairingAgainReplacesItsOwnReaderWithoutAsking(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab")
	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("first Run: %v", err)
	}

	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab")
	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("second Run: %v", err)
	}

	for _, prompt := range p.terminal.Prompts() {
		if strings.Contains(prompt, "Replace") {
			t.Errorf("pair asked %q about a reader it wrote itself", prompt)
		}
	}
	if len(p.readers.All()) != 1 {
		t.Errorf("readers = %v, want the one replaced in place", p.readers.All())
	}
}

func TestPasswordStdinReadsAPipedLineAndChecksTheKeyOnlyWhileAuthenticating(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.HasNoTerminal()
	p.terminal.WillPipe(bridgePassword)
	p.terminal.WillAnswer("lab")

	err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin, PasswordFromStdin: true})
	if err != nil {
		t.Fatalf("Run: %v", err)
	}

	if sent := p.probe.PasswordsSent(); len(sent) != 1 || sent[0] != bridgePassword {
		t.Errorf("passwords sent %v, want the piped one", sent)
	}
	if secret, _ := p.credentials.Secret("lab"); secret != bridgePassword {
		t.Errorf("stored %q", secret)
	}
}

func TestAnEmptyPipedPasswordIsRefused(t *testing.T) {
	p := newPairing(t, nvdaAnswer())

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin, PasswordFromStdin: true}); err == nil {
		t.Fatal("an empty password was sent")
	}
	if len(p.probe.PasswordsSent()) != 0 {
		t.Error("an empty password reached the bridge")
	}
}

func TestNoStoreWritesTheReaderAndNamesTheVariableInstead(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab")

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin, NoStore: true}); err != nil {
		t.Fatalf("Run: %v", err)
	}

	p.written(t, "lab")
	if _, stored := p.credentials.Secret("lab"); stored {
		t.Error("--no-store stored the password")
	}
	if said := strings.Join(p.terminal.Said(), "\n"); !strings.Contains(said, "FAKE_CREDENTIAL_LAB") {
		t.Errorf("the variable to set was not printed:\n%s", said)
	}
}

func TestThePasswordIsNeverSaid(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab")

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err != nil {
		t.Fatalf("Run: %v", err)
	}
	for _, line := range append(p.terminal.Said(), p.terminal.Prompts()...) {
		if strings.Contains(line, bridgePassword) {
			t.Errorf("the password was shown: %q", line)
		}
	}
}

func TestANameWithSpacesIsRefused(t *testing.T) {
	p := newPairing(t, nvdaAnswer())
	p.terminal.WillTypeSecret(bridgePassword)
	p.terminal.WillAnswer("lab nvda")

	if err := p.pair.Run(controllers.PairRequest{Address: bridgeAddress, Fingerprint: bridgePin}); err == nil {
		t.Fatal("a name with a space was accepted")
	}
}
