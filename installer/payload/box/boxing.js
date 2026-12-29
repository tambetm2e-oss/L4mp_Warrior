function l4mpResultCardBounds(slot, navigationBottom, resultsRight, width, height) {
    const gap = 16;
    const referenceWidth = Math.min(width, height * 16 / 9);
    const targetWidth = Math.round(referenceWidth * 400 / 2560);
    const top = navigationBottom + gap;
    const availableWidth = width - resultsRight - 2 * gap;
    const availableHeight = height - top - gap;
    const cardWidth = Math.min(targetWidth, Math.floor(availableWidth), Math.floor(availableHeight * 16 / 9));
    if (cardWidth < 144) return null;

    return {
        width: cardWidth,
        height: cardWidth * 9 / 16,
        left: width - gap - cardWidth - slot.left,
        top: top - slot.top
    };
}

function L4mpResultsCard({status, fallback, animationCss}) {
    const slot = (0,Ea.useRef)(null);
    const [bounds, setBounds] = (0,Ea.useState)(null);
    (0,Ea.useLayoutEffect)(() => {
        const node = slot.current;
        if (!node) return;
        const wrapper = node.parentElement.parentElement;
        const results = wrapper.parentElement;
        const navigation = document.querySelector("." + Mf.navigation);
        if (!results || !navigation) return;
        const measure = () => {
            const next = l4mpResultCardBounds(
                node.getBoundingClientRect(), navigation.getBoundingClientRect().bottom,
                results.getBoundingClientRect().right, window.innerWidth, window.innerHeight
            );
            setBounds(previous => JSON.stringify(previous) === JSON.stringify(next) ? previous : next);
        };
        const observer = typeof ResizeObserver === "function" ? new ResizeObserver(measure) : null;
        if (observer) {
            observer.observe(node);
            observer.observe(navigation);
            observer.observe(results);
        }
        window.addEventListener("resize", measure);
        const timers = [0, 200, 500].map(delay => window.setTimeout(measure, delay));
        return () => {
            window.removeEventListener("resize", measure);
            timers.forEach(timer => window.clearTimeout(timer));
            if (observer) observer.disconnect();
        };
    }, []);
    return (0,Xa.jsxs)("div", {
        ref:slot,
        style:{position:"absolute",top:0,right:0,bottom:0,left:0,pointerEvents:"none"},
        children:[
            !bounds && (0,Xa.jsx)("div", {
                className:rm, style:{position:"absolute",left:0,right:0,bottom:0,textAlign:"center"},
                "data-test-id":"winStatus", children:fallback
            }),
            bounds && (0,Xa.jsx)("style",{children:animationCss}),
            bounds && (0,Xa.jsx)("div", {
                className:"l4mp-boxing-clip", role:"img", "aria-label":fallback, "data-test-id":"winStatus",
                style:{
                    position:"absolute", left:bounds.left+"px", top:bounds.top+"px",
                    width:bounds.width+"px", height:bounds.height+"px",
                    backgroundImage:"url(./l4mp-boxing-"+(status==="tie"?"draw":status)+".png)"
                }
            },status)
        ]
    });
}