import { test, expect } from '@playwright/test';

test.describe('Login Tests', () => {
    test.beforeEach(async ({ page }) => {
        await page.goto('index.html');
    });

    test('Verify successful login with valid admin credentials', async ({ page }) => {
        await page.getByRole('textbox', { name: 'Username' }).fill('admin');
        await page.getByRole('textbox', { name: 'Password' }).fill('losses2026');
        await page.getByRole('button', { name: 'Log in' }).click();
        await expect(page).toHaveURL('home.html');
        await expect(page.getByText('Losses statistics in Russia-Ukraine war', { exact: true })).toBeVisible();

    });

    test('Verify error message for locked user', async ({ page }) => {
        await page.getByRole('textbox', { name: 'Username' }).fill('locked_user');
        await page.getByRole('textbox', { name: 'Password' }).fill('losses2026');
        await page.getByRole('button', { name: 'Log in' }).click();
        await expect(page).not.toHaveURL(/home\.html/);
        await expect(page.getByText('Your account has been locked. Please contact support.', { exact: true })).toBeVisible();
    });

    test('Verify error message for expired user', async ({ page }) => {
        await page.getByRole('textbox', { name: 'Username' }).fill('expired_user');
        await page.getByRole('textbox', { name: 'Password' }).fill('losses2026');
        await page.getByRole('button', { name: 'Log in' }).click();
        await expect(page).not.toHaveURL(/home\.html/);
        await expect(page.getByText('Your account has expired. Please renew your access.', { exact: true })).toBeVisible();
    });

    test('Verify error message for invalid credentials', async ({ page }) => {
        await page.getByRole('textbox', { name: 'Username' }).fill('invalid_user');
        await page.getByRole('textbox', { name: 'Password' }).fill('invalid_password');
        await page.getByRole('button', { name: 'Log in' }).click();
        await expect(page).not.toHaveURL(/home\.html/);
        await expect(page.getByText('Invalid username or password.', { exact: true })).toBeVisible();
    });

    test('Verify log out functionality', async ({ page }) => {
        await page.getByRole('textbox', { name: 'Username' }).fill('admin');
        await page.getByRole('textbox', { name: 'Password' }).fill('losses2026');
        await page.getByRole('button', { name: 'Log in' }).click();
        await expect(page).toHaveURL('home.html');
        await page.getByRole('button', { name: 'Log out' }).click();
        await expect(page).toHaveURL('index.html');
        await expect(page.getByRole('textbox', { name: 'Username' })).toBeEmpty();
        await expect(page.getByRole('textbox', { name: 'Password' })).toBeEmpty();
        await page.goBack();
        await expect(page).toHaveURL('index.html');
    });
});
