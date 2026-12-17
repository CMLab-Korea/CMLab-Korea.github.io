const assert = require('node:assert/strict');
const {spawn, spawnSync} = require('node:child_process');
const {mkdtempSync, rmSync} = require('node:fs');
const {once} = require('node:events');
const {tmpdir} = require('node:os');
const {join} = require('node:path');

async function withChromium(run) {
  const chromium = [process.env.CHROME_BIN, 'google-chrome', 'chromium'].filter(Boolean)
    .find(command => spawnSync(command, ['--version']).status === 0);
  assert.ok(chromium, 'Install Chromium or set CHROME_BIN to run the rendering regression.');

  const dir = mkdtempSync(join(tmpdir(), 'cmlab-browser-regression-'));
  let browser;
  try {
    browser = spawn(chromium, ['--headless', '--no-sandbox', '--disable-dev-shm-usage',
      '--no-first-run', '--disable-component-update', '--disable-background-networking',
      '--host-resolver-rules=MAP * ~NOTFOUND', '--remote-debugging-pipe',
      '--user-data-dir=' + join(dir, 'browser'), 'about:blank'],
    {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe']});
    const input = browser.stdio[3];
    const output = browser.stdio[4];
    let sequence = 0;
    let buffer = '';
    output.setEncoding('utf8');
    const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
      const id = ++sequence;
      const receive = chunk => {
        buffer += chunk;
        let end;
        while ((end = buffer.indexOf('\0')) >= 0) {
          const response = JSON.parse(buffer.slice(0, end));
          buffer = buffer.slice(end + 1);
          if (response.id !== id) continue;
          clearTimeout(timeout);
          output.removeListener('data', receive);
          if (response.error) reject(Error(response.error.message));
          else resolve(response.result);
          break;
        }
      };
      const timeout = setTimeout(() => {
        output.removeListener('data', receive);
        reject(Error('Chrome command timed out: ' + method));
      }, method === 'Target.createTarget' ? 20_000 : 5_000);
      output.on('data', receive);
      input.write(JSON.stringify({id, method, params, sessionId}) + '\0');
    });
    return await run(async (template, expression) => {
      const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
      const {sessionId} = await send('Target.attachToTarget', {targetId, flatten: true});
      const {frameTree} = await send('Page.getFrameTree', {}, sessionId);
      await send('Page.setDocumentContent', {frameId: frameTree.frame.id, html: template}, sessionId);
      const result = await send('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}, sessionId);
      await send('Target.closeTarget', {targetId});
      if (result.exceptionDetails) throw Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
      return result.result.value;
    });
  } finally {
    if (browser && browser.exitCode === null && browser.signalCode === null) {
      const exited = once(browser, 'exit');
      browser.kill();
      await exited;
    }
    try {
      rmSync(dir, {recursive: true, force: true, maxRetries: 5, retryDelay: 150});
    } catch (error) {
      // Chrome helpers can briefly retain their temporary profile after browser exit.
      if (!['ENOTEMPTY', 'EBUSY'].includes(error.code)) throw error;
    }
  }
}

module.exports = {withChromium};
