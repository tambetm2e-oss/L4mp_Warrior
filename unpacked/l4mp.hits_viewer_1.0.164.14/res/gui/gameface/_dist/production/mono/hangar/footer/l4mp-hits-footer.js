engine.whenReady.then(() => {
    const root = document.getElementById('root');
    const model = window.model;
    if (!root || typeof model?.onL4mpHitsReady !== 'function' ||
        typeof model.onL4mpHitsOpen !== 'function') {
        return;
    }

    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'l4mp-hits-footer';
    button.textContent = 'Battle Hits';
    button.style.display = 'none';

    const updateVisibility = () => {
        button.style.display = model.l4mpHitsVisible ? '' : 'none';
        if (model.l4mpHitsReviewOpen) {
            root.classList.add('l4mp-hits-review-open');
        } else {
            root.classList.remove('l4mp-hits-review-open');
        }
    };
    button.addEventListener('click', event => {
        event.stopPropagation();
        model.onL4mpHitsOpen();
    });

    let announced = false;
    const mount = () => {
        const section = root.querySelector('[data-test-id="menu"]')?.parentElement;
        if (!section) {
            return;
        }
        if (button.parentElement !== section) {
            section.insertBefore(button, section.firstChild);
        }
        updateVisibility();
        if (!announced) {
            announced = true;
            model.onL4mpHitsReady();
        }
    };
    const observer = new MutationObserver(mount);
    // The ready command crosses the Python bridge asynchronously. Re-read
    // the model after the first paint, even if the initial event was batched.
    const timers = [50, 250, 1000, 3000].map(delay =>
        window.setTimeout(updateVisibility, delay));
    engine.on('self.onShowingStatusChanged', updateVisibility);
    observer.observe(root, {childList: true, subtree: true});
    const subscription = viewEnv.addDataChangedCallback('model', 0, true);
    const onDataChanged = () => updateVisibility();
    engine.on('viewEnv.onDataChanged', onDataChanged);
    window.addEventListener('unload', () => {
        observer.disconnect();
        timers.forEach(id => window.clearTimeout(id));
        engine.off('self.onShowingStatusChanged', updateVisibility);
        engine.off('viewEnv.onDataChanged', onDataChanged);
        viewEnv.removeDataChangedCallback(subscription, 0);
    });
    mount();
});
