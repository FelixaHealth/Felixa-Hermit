if ('serviceWorker' in navigator) addEventListener('load', () => navigator.serviceWorker.register('/master-sw.js').catch(() => {}));
