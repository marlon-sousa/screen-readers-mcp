// screenreader-mcp adapters -- HTTPFetcher: one HTTPS GET.
// Copyright (C) 2026 Marlon Brandao de Sousa. GPL-2. See COPYING.txt.
//
// ROLE: leaf adapter implementing adapters/ports/fetcher.go with net/http.
// BUILT BY: wiring/wiring.go and cmd/screenreader-mcp/check_update.go.
package releases

import (
	"context"
	"fmt"
	"io"
	"net/http"

	adapterports "github.com/marlon-sousa/screen-readers-mcp/server/adapters/ports"
	"github.com/marlon-sousa/screen-readers-mcp/server/version"
)

const maxBody = 1 << 20

type HTTPFetcher struct{}

var _ adapterports.Fetcher = HTTPFetcher{}

func (HTTPFetcher) Fetch(ctx context.Context, url string) ([]byte, error) {
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}
	request.Header.Set("User-Agent", "screenreader-mcp/"+version.Version)
	response, err := http.DefaultClient.Do(request)
	if err != nil {
		return nil, err
	}
	defer response.Body.Close()
	if response.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("%s answered %s", url, response.Status)
	}
	return io.ReadAll(io.LimitReader(response.Body, maxBody))
}
