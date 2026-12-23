// Progress Dashboard Animation + Live Summary Hydration

document.addEventListener("DOMContentLoaded", function () {
    const cards = document.querySelectorAll(".card");
    cards.forEach((card, index) => {
        card.style.opacity = "0";
        setTimeout(() => {
            card.style.transition = "opacity 0.7s ease";
            card.style.opacity = "1";
        }, index * 150);
    });

    if (!window.CG_CONFIG) return;

    fetch(window.CG_CONFIG.apiUrl("/api/dashboard/summary"), {
        credentials: "include",
        cache: "no-store",
    })
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
            if (!data || data.status !== "success") return;

            const profile = document.getElementById("dashProfile");
            if (profile && data.user_id) {
                profile.textContent = "";
                const icon = document.createElement("i");
                icon.className = "fa-solid fa-user-circle";
                profile.appendChild(icon);
                profile.appendChild(document.createTextNode(" " + data.user_id));
            }

            const interviewCount = document.getElementById("dashInterviewCount");
            const interviewMeta = document.getElementById("dashInterviewMeta");
            const interviewPct = document.getElementById("dashInterviewPct");
            const interviewBar = document.getElementById("dashInterviewBar");
            if (interviewCount && data.interviews) {
                interviewCount.textContent = String(data.interviews.completed);
                if (interviewMeta) {
                    interviewMeta.textContent =
                        data.interviews.average_score != null
                            ? `Avg Score: ${Math.round(data.interviews.average_score)}/100`
                            : "Interviews Completed";
                }
                if (data.interviews.average_score != null) {
                    const avg = Math.round(data.interviews.average_score);
                    if (interviewPct) interviewPct.textContent = avg + "%";
                    if (interviewBar) interviewBar.style.width = avg + "%";
                }
            }

            const codingCount = document.getElementById("dashCodingCount");
            if (codingCount && data.coding) {
                codingCount.textContent = String(data.coding.solved);
            }

            const aptitudeCount = document.getElementById("dashAptitudeCount");
            const aptitudeMeta = document.getElementById("dashAptitudeMeta");
            const aptitudePct = document.getElementById("dashAptitudePct");
            const aptitudeBar = document.getElementById("dashAptitudeBar");
            if (aptitudeCount && data.aptitude) {
                aptitudeCount.textContent = String(data.aptitude.attempts);
                const avg = Math.round(data.aptitude.average || 0);
                if (aptitudeMeta) {
                    aptitudeMeta.textContent =
                        data.aptitude.attempts > 0
                            ? `Avg: ${avg}% · Best: ${Math.round(data.aptitude.best || 0)}%`
                            : "Tests Completed";
                }
                if (aptitudePct) aptitudePct.textContent = avg + "%";
                if (aptitudeBar) aptitudeBar.style.width = avg + "%";
            }

            const atsScore = document.getElementById("dashAtsScore");
            const atsMeta = document.getElementById("dashAtsMeta");
            if (atsScore && data.resume && data.resume.uploaded && data.resume.ats_score != null) {
                atsScore.textContent = data.resume.ats_score + "%";
                if (atsMeta) {
                    atsMeta.textContent = `${data.resume.rating || "Analyzed"} · ${data.resume.skills_count} skills found`;
                }
            }
        })
        .catch(() => {
            // Keep existing dashboard view if server is offline or unauthenticated
        });
});
