
/* ==========================================
   CAREERGENIE AI - 3D MOUSE FOLLOW EFFECT
========================================== */

document.addEventListener("DOMContentLoaded", () => {

    const cards = document.querySelectorAll(".cg-3d-card");

    const canTilt = window.matchMedia(
        "(hover: hover) and (pointer: fine)"
    ).matches;

    // No mouse tilt on touch devices or reduced-motion systems.
    const reduceMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
    ).matches;

    if (!canTilt || reduceMotion) return;

    cards.forEach(card => {

        card.addEventListener("pointermove", event => {

            const rect = card.getBoundingClientRect();

            const x = event.clientX - rect.left;
            const y = event.clientY - rect.top;

            const centerX = rect.width / 2;
            const centerY = rect.height / 2;

            // Calculate 3D rotation.
            const rotateX =
                ((centerY - y) / centerY) * 7;

            const rotateY =
                ((x - centerX) / centerX) * 7;

            // Update the light position.
            card.style.setProperty(
                "--glow-x",
                `${x}px`
            );

            card.style.setProperty(
                "--glow-y",
                `${y}px`
            );

            // Apply 3D movement.
            card.style.transform =
                `perspective(1000px)
                 rotateX(${rotateX}deg)
                 rotateY(${rotateY}deg)
                 scale3d(1.02, 1.02, 1.02)`;

        });

        // Reset card position.
        card.addEventListener("pointerleave", () => {

            card.style.transform =
                "perspective(1000px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)";

            card.style.setProperty("--glow-x", "50%");
            card.style.setProperty("--glow-y", "50%");

        });

    });

});
