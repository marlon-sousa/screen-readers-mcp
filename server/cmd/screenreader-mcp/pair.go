// screenreader-mcp -- the `pair` and `unpair` subcommands.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entry point for the two terminal-only subcommands: parse their flags, build their controllers, run.
// BUILT BY: main.go, when the first argument names a subcommand.
package main

import (
	"flag"
	"fmt"
	"io"
	"os"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/credentials"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/terminal"
	"github.com/marlon-sousa/screen-readers-mcp/server/config"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers"
)

const pairUsage = `usage: screenreader-mcp pair [--password-stdin] [--no-store] <address>:<port> <fingerprint>

Trusts the bridge at <address>:<port> whose key has <fingerprint>, all three
shown in the bridge's own dialog, for example:

  screenreader-mcp pair 192.168.1.20:8765 sha256=Wq3h...

The address may also be written as the endpoint, tls:192.168.1.20:8765.
The key is checked before the password is asked for, and the password is proved
before anything is written. The reader goes into readers.json and the password
into credentials.json, both in %s.

  --password-stdin  read the password from the first line of standard input
                    instead of asking; a second line, if any, is the reader name,
                    and a third answers any question about replacing a reader
  --no-store        verify the password but store it nowhere, and print the
                    environment variable that must supply it instead
`

const unpairUsage = `usage: screenreader-mcp unpair <reader name>

Removes a paired reader from readers.json and its password from
credentials.json, together, in %s.
`

// runSubcommand reports whether args named a subcommand, and its exit code.
func runSubcommand(args []string) (bool, int) {
	if len(args) == 0 {
		return false, 0
	}
	switch args[0] {
	case "pair":
		return true, report(runPair(args[1:]))
	case "unpair":
		return true, report(runUnpair(args[1:]))
	case "check-update":
		return true, runCheckUpdate(args[1:], os.Stdout)
	default:
		return false, 0
	}
}

func report(err error) int {
	if err == nil {
		return 0
	}
	if err != flag.ErrHelp {
		fmt.Fprintf(os.Stderr, "screenreader-mcp: %v\n", err)
	}
	return 1
}

func runPair(args []string) error {
	dir, dirErr := config.UserDir()
	flags := flag.NewFlagSet("pair", flag.ContinueOnError)
	passwordStdin := flags.Bool("password-stdin", false, "")
	noStore := flags.Bool("no-store", false, "")
	positional, err := parseInterspersed(flags, args, pairUsage, dir)
	if err != nil {
		return err
	}
	if len(positional) != 2 {
		fmt.Fprintf(os.Stderr, pairUsage, dir)
		return fmt.Errorf("pair takes two arguments, the bridge's <address>:<port> and its fingerprint")
	}
	if dirErr != nil {
		return dirErr
	}

	clock := adapters.NewSystemClock()
	shipped, err := config.Load(config.Options{})
	if err != nil {
		return err
	}
	pair := controllers.NewPair(
		terminal.NewConsole(),
		credentials.NewStore(os.LookupEnv, credentials.NewOSSecretFile(config.CredentialsPath(dir))),
		bridge.NewPairingProbe(bridge.DialPinned, clock, adapters.NewStderrLog(false)),
		config.NewUserFile(dir),
		shipped,
	)
	return pair.Run(controllers.PairRequest{
		Address:           positional[0],
		Fingerprint:       positional[1],
		PasswordFromStdin: *passwordStdin,
		NoStore:           *noStore,
	})
}

func runUnpair(args []string) error {
	dir, dirErr := config.UserDir()
	flags := flag.NewFlagSet("unpair", flag.ContinueOnError)
	positional, err := parseInterspersed(flags, args, unpairUsage, dir)
	if err != nil {
		return err
	}
	if len(positional) != 1 {
		fmt.Fprintf(os.Stderr, unpairUsage, dir)
		return fmt.Errorf("unpair takes exactly one reader name")
	}
	if dirErr != nil {
		return dirErr
	}
	unpair := controllers.NewUnpair(
		terminal.NewConsole(),
		credentials.NewStore(os.LookupEnv, credentials.NewOSSecretFile(config.CredentialsPath(dir))),
		config.NewUserFile(dir),
	)
	return unpair.Run(positional[0])
}

// parseInterspersed accepts flags after the positional argument too, where a person tends to add them.
func parseInterspersed(flags *flag.FlagSet, args []string, usage, dir string) ([]string, error) {
	flags.SetOutput(io.Discard)
	flags.Usage = func() { fmt.Fprintf(os.Stderr, usage, dir) }
	var positional []string
	for {
		if err := flags.Parse(args); err != nil {
			if err != flag.ErrHelp {
				flags.Usage()
			}
			return nil, err
		}
		if flags.NArg() == 0 {
			return positional, nil
		}
		positional = append(positional, flags.Arg(0))
		args = flags.Args()[1:]
	}
}
