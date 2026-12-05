// screenreader-mcp -- the `check-update` subcommand.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: entry point for asking, from a terminal, whether a newer server is published.
// BUILT BY: pair.go's runSubcommand, when the first argument is check-update.
package main

import (
	"context"
	"fmt"
	"io"
	"os"
	"time"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/releases"
	"github.com/marlon-sousa/screen-readers-mcp/server/version"
	"github.com/marlon-sousa/screen-readers-mcp/server/wiring"
)

const noUpdateCheckVariable = "SCREENREADER_MCP_NO_UPDATE_CHECK"

const checkUpdateLimit = 15 * time.Second

func updateCheckTurnedOff() bool {
	_, set := os.LookupEnv(noUpdateCheckVariable)
	return set
}

// runCheckUpdate asks even when the automatic check is turned off, because a person typed the question.
func runCheckUpdate(args []string, out io.Writer) int {
	if len(args) != 0 {
		fmt.Fprintln(os.Stderr, "usage: screenreader-mcp check-update")
		return 2
	}
	ctx, cancel := context.WithTimeout(context.Background(), checkUpdateLimit)
	defer cancel()
	check := wiring.NewUpdateCheck()
	if err := check.Run(ctx); err != nil {
		fmt.Fprintf(os.Stderr, "screenreader-mcp: could not read %s: %v\n", releases.FeedURL, err)
		return 1
	}
	updates := check.Updates("", "")
	if len(updates) == 0 {
		fmt.Fprintf(out, "screenreader-mcp %s is the newest version published for it.\n", version.Version)
		return 0
	}
	update := updates[0]
	fmt.Fprintf(out, "screenreader-mcp %s is published; this is %s.\nDownload it from %s\n",
		update.Latest, update.Current, update.Notes)
	return 0
}
