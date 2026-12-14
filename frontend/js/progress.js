// Progress Dashboard Animation

document.addEventListener("DOMContentLoaded", function () {

    const cards = document.querySelectorAll(".card");

    cards.forEach((card, index) => {
        card.style.opacity = "0";

        setTimeout(() => {
            card.style.transition = "opacity 0.7s ease";
            card.style.opacity = "1";
        }, index * 150);
    });

});