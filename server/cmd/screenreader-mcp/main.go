// screenreader-mcp -- the entry point.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entry point only: dispatch a subcommand, or parse flags, hand them to wiring, run.
//
// Only --version, --print-default-config and the subcommands write to stdout, and they exit before any MCP frame.
package main

import (
	"context"
	"flag"
	"fmt"
	"os"

	"github.com/marlon-sousa/screen-readers-mcp/server/config"
	"github.com/marlon-sousa/screen-readers-mcp/server/version"
	"github.com/marlon-sousa/screen-readers-mcp/server/wiring"
)

// readerFlags preserves the order given, which is the order a reader's endpoints are tried in.
type readerFlags []string

func (f *readerFlags) String() string { return fmt.Sprint(*f) }

func (f *readerFlags) Set(value string) error {
	*f = append(*f, value)
	return nil
}

func main() {
	if handled, code := runSubcommand(os.Args[1:]); handled {
		os.Exit(code)
	}

	var readers readerFlags
	flag.Var(&readers, "reader",
		"name=spec endpoint override, repeatable and highest precedence "+
			"(e.g. nvda=local:nvdaMcpBridge); a reader on another machine is added with "+
			"`screenreader-mcp pair` instead")
	configPath := flag.String("config", "",
		"path to a JSON file replacing or extending the embedded reader defaults")
	printDefaults := flag.Bool("print-default-config", false,
		"print the embedded reader defaults and exit")
	showVersion := flag.Bool("version", false, "print the version and exit")
	verbose := flag.Bool("verbose", false, "log debug detail to stderr")
	flag.Usage = func() {
		fmt.Fprint(flag.CommandLine.Output(), "usage: screenreader-mcp [flags]\n"+
			"       screenreader-mcp pair [--password-stdin] [--no-store] <address>:<port> <fingerprint>\n"+
			"       screenreader-mcp unpair <reader name>\n\nflags:\n")
		flag.PrintDefaults()
	}
	flag.Parse()

	if *showVersion {
		fmt.Println(version.Version)
		return
	}
	if *printDefaults {
		os.Stdout.Write(config.DefaultsJSON())
		return
	}

	server, err := wiring.Build(wiring.Options{
		ConfigPath:  *configPath,
		ReaderFlags: readers,
		Verbose:     *verbose,
	})
	if err != nil {
		fmt.Fprintf(os.Stderr, "screenreader-mcp: %v\n", err)
		os.Exit(1)
	}

	if err := server.Run(context.Background()); err != nil {
		fmt.Fprintf(os.Stderr, "screenreader-mcp: %v\n", err)
		os.Exit(1)
	}
}
