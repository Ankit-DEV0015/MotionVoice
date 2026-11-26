import { test, expect } from '@playwright/test';

test.describe('MotionVoice Live E2E (Simulated Webcam & Full Stack)', () => {
  const uniqueEmail = `qa_pw_${Date.now()}@example.com`;

  test('full user journey: register, create 3 gestures, live communication, simulated webcam WS, history & settings', async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });

    // 1. Landing page
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Your movements. Your voice.' })).toBeVisible();
    await expect(page.getByRole('link', { name: /Start Communicating/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Train Your Gestures/i })).toBeVisible();

    // 2. Register
    await page.getByRole('link', { name: 'Get Started' }).click();
    await expect(page).toHaveURL(/\/register/);
    await page.getByLabel('Full name').fill('QA Playwright User');
    await page.getByLabel('Email address').fill(uniqueEmail);
    await page.getByLabel(/Password/i).fill('StrongPassword123!');
    await page.getByRole('button', { name: 'Create account' }).click();

    // 3. Dashboard
    await expect(page).toHaveURL(/\/dashboard/, { timeout: 15_000 });
    await expect(page.getByRole('heading', { name: /Overview/i })).toBeVisible();
    await expect(page.getByText('Trained Gestures')).toBeVisible();

    // 4. Training Studio — create the 3 requested gestures
    await page.getByRole('link', { name: 'Train Gestures' }).click();
    await expect(page).toHaveURL(/\/train/);

    const gesturesToCreate = [
      { name: 'Open palm', phrase: 'I need water.' },
      { name: 'Closed fist', phrase: 'I need help.' },
      { name: 'Thumbs up', phrase: 'Yes.' },
    ];

    for (const g of gesturesToCreate) {
      await page.getByRole('button', { name: '1. Define Gesture' }).click();
      await page.getByPlaceholder('e.g., Gentle Wave').fill(g.name);
      await page.getByPlaceholder('e.g., I would like some water please.').fill(g.phrase);
      await page.getByRole('button', { name: /Create & Record/i }).click();
      await expect(page.getByRole('heading', { name: 'Recording Target' })).toBeVisible();
    }

    // 5. Gesture Library — verify all 3 gestures persisted
    await page.getByRole('link', { name: 'Gesture Library' }).click();
    await expect(page).toHaveURL(/\/gestures/);
    await expect(page.getByRole('heading', { name: 'Open palm' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Closed fist' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Thumbs up' })).toBeVisible();

    // 6. Live Communication — quick buttons + simulated webcam WebSocket
    await page.getByRole('link', { name: 'Live Communication' }).click();
    await expect(page).toHaveURL(/\/communicate/);

    // Quick communication buttons (work without camera)
    await page.getByRole('button', { name: 'I need water.' }).click();
    await expect(page.locator('[aria-live="polite"]')).toContainText('I need water.');

    await page.getByRole('button', { name: 'I need help.' }).click();
    await expect(page.locator('[aria-live="polite"]')).toContainText('I need help.');

    // Test Repeat & Cancel buttons
    await page.getByRole('button', { name: 'Repeat' }).click();
    await page.getByRole('button', { name: 'Cancel' }).click();

    // Start simulated webcam and verify WebSocket connects & streams frames
    await page.getByRole('button', { name: 'Start Camera' }).click();
    await expect(page.getByText('connected', { exact: false })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText('IDLE')).toBeVisible();
    await page.getByRole('button', { name: 'Stop Camera' }).click();
    await expect(page.getByText('Camera is turned off')).toBeVisible();

    // 7. Communication History — verify persisted events and submit feedback
    await page.getByRole('link', { name: 'Communication History' }).click();
    await expect(page).toHaveURL(/\/history/);
    await expect(page.getByRole('cell', { name: 'I need water.' }).first()).toBeVisible();
    await page.getByRole('button', { name: 'Correct' }).first().click();

    // 8. Settings — verify accessibility & recognition controls
    await page.getByRole('link', { name: 'Settings' }).click();
    await expect(page).toHaveURL(/\/settings/);
    await expect(page.getByText('Accessibility Preferences')).toBeVisible();
    await expect(page.getByText('Intent Recognition & Speech')).toBeVisible();
    await page.getByRole('button', { name: 'Save Settings' }).click();
    await expect(page.getByText('Settings saved.')).toBeVisible();

    expect(consoleErrors).toEqual([]);
  });

  test('camera permission denied / unavailable shows accessible error and quick buttons still work', async ({
    page,
  }) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, 'mediaDevices', {
        value: {
          getUserMedia: () =>
            Promise.reject(new DOMException('Permission denied', 'NotAllowedError')),
        },
        configurable: true,
      });
    });

    // Register a user quickly
    await page.goto('/register');
    await page.getByLabel('Full name').fill('NoCam User');
    await page.getByLabel('Email address').fill(`nocam_${Date.now()}@example.com`);
    await page.getByLabel(/Password/i).fill('StrongPassword123!');
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page).toHaveURL(/\/dashboard/, { timeout: 15_000 });

    await page.getByRole('link', { name: 'Live Communication' }).click();
    await page.getByRole('button', { name: 'Start Camera' }).click();
    await expect(page.getByRole('alert')).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText('Camera Unavailable')).toBeVisible();
    await expect(page.getByText(/Camera permission denied/i)).toBeVisible();

    // Quick communication button still works despite camera error
    await page.getByRole('button', { name: 'Yes.' }).click();
    await expect(page.locator('[aria-live="polite"]')).toContainText('Yes.');
  });
});
