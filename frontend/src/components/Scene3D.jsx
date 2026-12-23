import { useEffect, useRef } from 'react';

/* Monochrome 3D: liquid-chrome sculpture, orbit rings and a dust field that react to pointer and scroll.
   Three.js + GSAP load lazily; without WebGL the hero video stays as it is. */
export default function Scene3D() {
  const ref = useRef(null);
  const grabRef = useRef(null);
  useEffect(() => {
    const host = ref.current;
    if (!host || !window.WebGLRenderingContext || !window.matchMedia) return undefined;
    let dead = false, clean = () => {};
    Promise.all([import('three'), import('gsap'), import('gsap/ScrollTrigger')]).then(([THREE, { gsap }, { ScrollTrigger }]) => {
      if (dead) return;
      let renderer;
      try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }); } catch (e) { return; }
      const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
      host.appendChild(renderer.domElement);
      const scene = new THREE.Scene();
      const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 60);
      camera.position.z = 11;

      /* black studio with white softboxes = high-contrast chrome */
      const studio = new THREE.Scene();
      const panel = new THREE.PlaneGeometry(1, 1);
      const panels = [[0, 6, 1, 10, 3, 3], [-7, 1, 2, 1.2, 9, 2.4], [7, -1, -1, 2.5, 8, 1.4], [2, -6, 3, 8, 1, 0.8], [-3, 2, -7, 6, 0.6, 2]];
      panels.forEach(([x, y, z, w, h, k]) => {
        const p = new THREE.Mesh(panel, new THREE.MeshBasicMaterial({ color: new THREE.Color(0xf1d3c4).multiplyScalar(k), side: THREE.DoubleSide }));
        p.position.set(x, y, z); p.scale.set(w, h, 1); p.lookAt(0, 0, 0); studio.add(p);
      });
      const pmrem = new THREE.PMREMGenerator(renderer);
      const env = pmrem.fromScene(studio, 0.02).texture;
      scene.environment = env;

      const uTime = { value: 0 }, uAmp = { value: 1 };
      const chrome = new THREE.MeshStandardMaterial({ color: 0xe8c4b4, metalness: 1, roughness: 0.1 });
      chrome.onBeforeCompile = (sh) => {
        sh.uniforms.uTime = uTime;
        sh.uniforms.uAmp = uAmp;
        sh.vertexShader = `uniform float uTime;
          uniform float uAmp;
          vec3 wob(vec3 p){
            vec3 n = normalize(p);
            float d = sin(n.x*3.1+uTime)*0.16 + sin(n.y*4.3-uTime*1.2)*0.13 + sin(n.z*3.7+uTime*0.8)*0.14;
            return n*(2.0+d*uAmp);
          }
          ` + sh.vertexShader
          .replace('#include <beginnormal_vertex>', `
            vec3 nn = normalize(position);
            vec3 t1 = normalize(cross(nn, abs(nn.y) < 0.99 ? vec3(0.,1.,0.) : vec3(1.,0.,0.)));
            vec3 t2 = cross(nn, t1);
            vec3 w0 = wob(nn);
            vec3 objectNormal = normalize(cross(wob(nn+t1*0.01)-w0, wob(nn+t2*0.01)-w0));`)
          .replace('#include <begin_vertex>', 'vec3 transformed = wob(position);');
      };
      const art = new THREE.Group();
      const blob = new THREE.Mesh(new THREE.SphereGeometry(2, 160, 120), chrome);
      art.add(blob);
      const rings = [3.1, 3.75, 4.5].map((r, i) => {
        const m = new THREE.Mesh(new THREE.TorusGeometry(r, 0.012 + (i === 0 ? 0.03 : 0), 12, 220), chrome.clone());
        m.material.onBeforeCompile = () => {};
        m.material.customProgramCacheKey = () => 'ring';
        m.rotation.set(1.25 + i * 0.22, i * 0.5, 0);
        art.add(m);
        return m;
      });
      /* small chrome moons make the rotation easy to read */
      const moons = [[3.1, 0.4, 0.17], [3.75, 2.6, 0.11], [4.5, 4.5, 0.14]].map(([r, a, size], i) => {
        const m = new THREE.Mesh(new THREE.SphereGeometry(size, 32, 24), rings[i].material.clone());
        m.position.set(Math.cos(a) * r, Math.sin(a) * r, 0);
        rings[i].add(m);
        return m;
      });
      const spin = new THREE.Group();
      spin.add(art);
      scene.add(spin);

      const N = 900, pos = new Float32Array(N * 3);
      for (let i = 0; i < N; i++) {
        pos[i * 3] = (Math.random() - 0.5) * 24;
        pos[i * 3 + 1] = (Math.random() - 0.5) * 16;
        pos[i * 3 + 2] = (Math.random() - 0.5) * 12 - 2;
      }
      const dustGeo = new THREE.BufferGeometry();
      dustGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({ color: 0xe8d8ce, size: 0.028, transparent: true, opacity: 0.55, depthWrite: false }));
      scene.add(dust);

      const look = { x: 0, y: 0 }, scroll = { p: 0 };
      /* drag state: free 360° trackball with inertia */
      const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), turn = new THREE.Quaternion();
      const drag = { on: false, x: 0, y: 0, vx: 0, vy: 0, moved: 0 };
      let pulse = 0;
      const rotate = (dx, dy) => {
        spin.quaternion.premultiply(turn.setFromAxisAngle(Y, dx));
        spin.quaternion.premultiply(turn.setFromAxisAngle(X, dy));
      };
      let raf = 0, on = true;
      const draw = (ms) => {
        const s = ms / 1000;
        uTime.value = s;
        if (!drag.on && !still) {
          rotate(drag.vx, drag.vy);
          drag.vx *= 0.95; drag.vy *= 0.95;
        }
        pulse *= 0.93;
        uAmp.value = 1 + pulse * 2.4;
        /* pivot around the sculpture, not the screen centre */
        spin.position.y = 1.55 + scroll.p * 1.6;
        if (!drag.on) art.rotation.y += (look.x * 0.9 - art.rotation.y) * 0.04;
        if (!drag.on) art.rotation.x += (look.y * 0.5 - art.rotation.x) * 0.04;
        blob.rotation.y = s * 0.16 + scroll.p * 2.6;
        rings.forEach((r, i) => { r.rotation.z = s * (0.12 + i * 0.05) * (i % 2 ? -1 : 1) + scroll.p * 2; });
        art.scale.setScalar(0.66 + scroll.p * 0.4);
        art.position.y = 0;
        dust.rotation.y = s * 0.015 + look.x * 0.15;
        dust.position.y = scroll.p * 3;
        renderer.render(scene, camera);
      };
      const frame = (ms) => { raf = 0; draw(ms); if (on && !still) raf = requestAnimationFrame(frame); };
      const resize = () => {
        const w = host.clientWidth || 1, h = host.clientHeight || 1;
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        draw(performance.now());
      };
      resize();
      const io = new IntersectionObserver(([e]) => { on = e.isIntersecting; if (on && !raf && !still) raf = requestAnimationFrame(frame); });
      io.observe(host);
      const onMove = (e) => { look.x = e.clientX / window.innerWidth - 0.5; look.y = e.clientY / window.innerHeight - 0.5; };
      window.addEventListener('resize', resize);
      window.addEventListener('pointermove', onMove, { passive: true });
      /* grab zone over the sculpture: swipes outside it still scroll the page */
      const pad = grabRef.current;
      const down = (e) => {
        drag.on = true; drag.x = e.clientX; drag.y = e.clientY; drag.vx = drag.vy = drag.moved = 0;
        try { pad.setPointerCapture(e.pointerId); } catch (err) { /* capture is optional */ }
        pad.classList.add('dragging');
      };
      const move = (e) => {
        if (!drag.on) return;
        const k = (Math.PI * 1.6) / (pad.clientWidth || 440);
        drag.vx = (e.clientX - drag.x) * k; drag.vy = (e.clientY - drag.y) * k;
        drag.moved += Math.abs(drag.vx) + Math.abs(drag.vy);
        drag.x = e.clientX; drag.y = e.clientY;
        rotate(drag.vx, drag.vy);
        if (still) draw(performance.now());
      };
      const up = (e) => {
        if (!drag.on) return;
        drag.on = false;
        pad.classList.remove('dragging');
        if (e.type === 'pointerup' && drag.moved < 0.08) pulse = 1; /* tap = liquid ripple */
      };
      const keys = (e) => {
        const d = { ArrowLeft: [-0.25, 0], ArrowRight: [0.25, 0], ArrowUp: [0, -0.25], ArrowDown: [0, 0.25] }[e.key];
        if (!d) return;
        e.preventDefault();
        rotate(d[0], d[1]);
        if (still) draw(performance.now());
      };
      const events = [['pointerdown', down], ['pointermove', move], ['pointerup', up], ['pointercancel', up], ['lostpointercapture', up], ['keydown', keys]];
      events.forEach(([n, f]) => pad.addEventListener(n, f));
      pad.hidden = false;
      let tween = null;
      if (!still) {
        gsap.registerPlugin(ScrollTrigger);
        tween = gsap.to(scroll, { p: 1, ease: 'none', scrollTrigger: { trigger: host.parentElement, start: 'top top', end: 'bottom top', scrub: 0.8 } });
      }
      clean = () => {
        cancelAnimationFrame(raf); io.disconnect();
        events.forEach(([n, f]) => pad.removeEventListener(n, f));
        pad.hidden = true;
        window.removeEventListener('resize', resize);
        window.removeEventListener('pointermove', onMove);
        if (tween) { if (tween.scrollTrigger) tween.scrollTrigger.kill(); tween.kill(); }
        scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
        panel.dispose(); studio.traverse((o) => { if (o.material) o.material.dispose(); });
        env.dispose(); pmrem.dispose(); renderer.dispose(); renderer.domElement.remove();
      };
    }).catch(() => {});
    return () => { dead = true; clean(); };
  }, []);
  return (
    <>
      <div className="scene3d" ref={ref} aria-hidden="true" />
      <div className="grab" ref={grabRef} hidden tabIndex={0} role="application" aria-label="3D sculpture. Drag or use arrow keys to rotate.">
        <span className="grab-hint" aria-hidden="true">↻ Drag to rotate 360°</span>
      </div>
    </>
  );
}
