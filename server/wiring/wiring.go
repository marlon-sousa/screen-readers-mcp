// screenreader-mcp -- the composition root.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
// ROLE: composition root, the only place that knows both the ports and the adapters.
// BUILT BY: cmd/screenreader-mcp/main.go, from the parsed flags.
package wiring

import (
	"context"
	"os"
	"time"

	"github.com/marlon-sousa/screen-readers-mcp/server/adapters"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/bridge"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/credentials"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/discovery"
	mcpadapter "github.com/marlon-sousa/screen-readers-mcp/server/adapters/mcp"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/releases"
	"github.com/marlon-sousa/screen-readers-mcp/server/adapters/wire"
	"github.com/marlon-sousa/screen-readers-mcp/server/config"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/controllers/tools"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/entities"
	"github.com/marlon-sousa/screen-readers-mcp/server/domain/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/version"
)

const updateCheckLimit = 5 * time.Second

type Options struct {
	ConfigPath string

	ReaderFlags []string

	// UserDir empty means the operating system's own, from config.UserDir.
	UserDir string

	Verbose bool

	NoUpdateCheck bool
}

type Server struct {
	MCP *mcpadapter.Server

	Connection *controllers.Connection

	Endpoints ports.EndpointSource

	Probe ports.EndpointProbe

	Dialer ports.SessionDialer

	// Updates is nil when the update check is turned off.
	Updates *controllers.UpdateCheck

	Clock ports.Clock
	Log   ports.Log
}

func Build(opts Options) (*Server, error) {
	log := adapters.NewStderrLog(opts.Verbose)
	clock := adapters.NewSystemClock()

	userFile, credentialStore := userLayer(opts.UserDir, log)
	endpoints, err := config.Load(config.Options{
		ConfigPath:  opts.ConfigPath,
		UserFile:    userFile,
		ReaderFlags: opts.ReaderFlags,
	})
	if err != nil {
		return nil, err
	}

	probe := discovery.NewLocalProbe(discovery.NewLocalDirectory())

	authenticator := bridge.NewAuthenticator(credentialStore, bridge.DialPinned, clock)
	dialer := bridge.NewHandshake(bridge.Dialers(authenticator), clock, log)

	registry := tools.BuildRegistry()

	// Bind comes last because the dispatcher it takes needs the connection controller.
	mcpServer, err := mcpadapter.NewServer(registry, log)
	if err != nil {
		return nil, err
	}

	connection := controllers.NewConnection(endpoints, probe, dialer, clock, log)

	// A nil *UpdateCheck inside the interface would not compare equal to nil, so the source stays unset instead.
	var updates *controllers.UpdateCheck
	var updateSource tools.UpdateSource
	if !opts.NoUpdateCheck {
		updates = NewUpdateCheck()
		updateSource = updates
	}

	mcpServer.Bind(
		tools.NewDispatcher(registry, connection, clock, log, entities.NewSessionRecord(), updateSource),
		connection,
		controllers.NewReaderGuidance(connection),
	)

	return &Server{
		MCP:        mcpServer,
		Connection: connection,
		Endpoints:  endpoints,
		Probe:      probe,
		Dialer:     dialer,
		Updates:    updates,
		Clock:      clock,
		Log:        log,
	}, nil
}

// NewUpdateCheck reads the project site's release feed over HTTPS.
func NewUpdateCheck() *controllers.UpdateCheck {
	feed := releases.NewFeed(releases.HTTPFetcher{}, releases.FeedURL)
	return controllers.NewUpdateCheck(feed, version.Version, wire.ProtocolVersion)
}

// userLayer degrades to no user file and environment-only credentials on a host with no configuration directory,
// so local readers still work there.
func userLayer(dir string, log ports.Log) (*config.UserFile, *credentials.Store) {
	if dir == "" {
		found, err := config.UserDir()
		if err != nil {
			log.Infof("%v; only the environment can supply credentials", err)
			return nil, credentials.NewStore(os.LookupEnv, nil)
		}
		dir = found
	}
	file := credentials.NewOSSecretFile(config.CredentialsPath(dir))
	return config.NewUserFile(dir), credentials.NewStore(os.LookupEnv, file)
}

// Run serves MCP over stdio until the host closes stdin. The heartbeat runs for
// the process's lifetime and is a no-op while nothing is connected.
func (s *Server) Run(ctx context.Context) error {
	heartbeat := make(chan struct{})
	go s.Connection.RunHeartbeat(heartbeat)

	if s.Updates != nil {
		go s.checkForUpdates(ctx)
	}

	defer func() {
		close(heartbeat)
		s.Connection.Close()
	}()

	s.Log.Infof("serving MCP over stdio; %d reader(s) configured", len(s.Endpoints.Readers()))
	return s.MCP.Run(ctx)
}

func (s *Server) checkForUpdates(ctx context.Context) {
	ctx, cancel := context.WithTimeout(ctx, updateCheckLimit)
	defer cancel()
	if err := s.Updates.Run(ctx); err != nil {
		s.Log.Debugf("update check did not finish: %v", err)
	}
}
