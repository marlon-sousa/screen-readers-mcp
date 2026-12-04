// screenreader-mcp adapters -- Server: the go-sdk stdio server.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: adapter serving MCP over stdio, or an in-memory transport in tests, with every tool registered once.
// BUILT BY: wiring/wiring.go.
//
// The tool list is constant: every tool goes on at Bind and none is ever added or removed.
// Stdout carries MCP frames and nothing else; everything this adapter says goes through the Log port to stderr.
package mcp

import (
	"context"
	"errors"
	"io"
	"sync"

	"github.com/modelcontextprotocol/go-sdk/jsonrpc"
	sdk "github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers/tools"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/version"
)

type Server struct {
	sdk      *sdk.Server
	registry *tools.Registry
	log      ports.Log

	// gone closes when the client's stream ends, after endedBy holds the read error that ended it; a Server serves one
	// client.
	gone     chan struct{}
	goneOnce sync.Once
	endedBy  error
}

// NewServer validates every tool's schema; nothing is registered until Bind.
func NewServer(registry *tools.Registry, log ports.Log) (*Server, error) {
	for _, tool := range registry.All() {
		if err := validateSchema(tool); err != nil {
			return nil, err
		}
	}

	return &Server{
		sdk: sdk.NewServer(&sdk.Implementation{
			Name:    "screenreader-mcp",
			Version: version.Version,
		}, nil),
		registry: registry,
		log:      log,
		gone:     make(chan struct{}),
	}, nil
}

// Bind registers every tool, gated or not; ToolContext enforces the feature gate on each call.
func (s *Server) Bind(dispatch *tools.Dispatcher, sessions SessionSource, guidance GuidanceSource) {
	for _, name := range s.registry.Catalog().All() {
		s.add(name, dispatch)
	}

	s.addInfoResource(sessions)
	s.addSessionRecordResource(dispatch.Record(), sessions)
	s.addGuidanceResource()
	s.addToolsResource()
	s.addReaderGuidanceResource(guidance)
	s.addKeyNotationResource(sessions)
}

// Run treats stdin EOF as success: it is the one expected end of life, and a bridge problem never ends the process.
// After EOF, the SDK reports the answer to a call still in flight as a failed write, which is that same end of life.
func (s *Server) Run(ctx context.Context) error {
	err := s.sdk.Run(ctx, s.watch(&sdk.StdioTransport{}))
	if err == nil || errors.Is(err, io.EOF) || s.clientHungUp() {
		return nil
	}
	return err
}

func (s *Server) clientHungUp() bool {
	select {
	case <-s.gone:
		return errors.Is(s.endedBy, io.EOF)
	default:
		return false
	}
}

// Connect serves one client over an in-memory transport, for the headless integration tier.
func (s *Server) Connect(ctx context.Context, transport sdk.Transport) (*sdk.ServerSession, error) {
	return s.sdk.Connect(ctx, s.watch(transport), nil)
}

// watch closes gone when a read fails: go-sdk 1.6.1 neither cancels a call in flight when the client's stream ends nor
// lets Run's context reach a handler, so a waiting listen_to_user would otherwise hold the reader until its timeout.
func (s *Server) watch(transport sdk.Transport) sdk.Transport {
	return &watchedTransport{Transport: transport, ended: func(err error) {
		s.goneOnce.Do(func() {
			s.endedBy = err
			close(s.gone)
		})
	}}
}

type watchedTransport struct {
	sdk.Transport
	ended func(error)
}

func (t *watchedTransport) Connect(ctx context.Context) (sdk.Connection, error) {
	conn, err := t.Transport.Connect(ctx)
	if err != nil {
		return nil, err
	}
	return &watchedConnection{Connection: conn, ended: t.ended}, nil
}

type watchedConnection struct {
	sdk.Connection
	ended func(error)
}

func (c *watchedConnection) Read(ctx context.Context) (jsonrpc.Message, error) {
	message, err := c.Connection.Read(ctx)
	if err != nil {
		c.ended(err)
	}
	return message, err
}

func (s *Server) add(name string, dispatch *tools.Dispatcher) {
	tool, known := s.registry.Lookup(name)
	if !known {
		// Unreachable while Registry.Catalog derives the catalog from the registry.
		s.log.Errorf("cannot register unknown tool %q", name)
		return
	}
	s.sdk.AddTool(declare(tool), handlerFor(dispatch, name, s.gone))
}
