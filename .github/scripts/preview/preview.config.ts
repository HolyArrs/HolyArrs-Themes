import { defineConfig, devices } from '@playwright/test';

// Theme previews: a real HolyArrs (built from the pinned ref, fresh config,
// the e2e fakes for every outside service) with the theme packs imported by
// hand. capture.sh copies this file to app/tests/setups/ and the spec to
// app/tests/theme-preview/ in that checkout, then runs it from app/frontend.
const port = process.env.HOLYARRS_E2E_PORT ?? '18741';

export default defineConfig({
	testDir: '../theme-preview',
	fullyParallel: false,
	workers: 1,
	// No retries: the first run makes the owner, so a retry could not start over.
	retries: 0,
	timeout: 600_000,
	reporter: [['list']],
	outputDir: '../../frontend/test-results/theme-preview',
	use: {
		...devices['Desktop Chrome'],
		baseURL: `http://127.0.0.1:${port}`,
		trace: 'off',
		// The full browser instead of the headless shell: it uses a graphics card when there is one, and records much smoother there.
		channel: 'chromium'
	},
	webServer: {
		command: 'node server.mjs',
		env: { HOLYARRS_E2E_PORT: port },
		url: `http://127.0.0.1:${port}/readyz`,
		reuseExistingServer: false,
		timeout: 300_000,
		stdout: 'ignore',
		stderr: 'pipe'
	},
	projects: [{ name: 'theme-preview', testMatch: 'capture.spec.ts' }]
});
