// KisanSetu client enhancements (Milestone 1)
document.addEventListener("DOMContentLoaded", function () {
  // Highlight selected role card on the registration page when changed.
  const roleSelect = document.getElementById("ks-role-select");
  const roleHint = document.getElementById("ks-role-hint");
  if (roleSelect && roleHint) {
    const descriptions = {
      farmer: "Create produce listings, compare buyer offers, and track pickups across Punjab & Haryana.",
      buyer: "Discover verified crop lots, filter by district & grade, and submit structured offers.",
      fpo_operator: "Manage member farmers and publish aggregated produce listings on their behalf.",
      transporter: "View assigned pickup & delivery jobs and update transit milestones.",
    };
    const updateHint = () => {
      roleHint.textContent = descriptions[roleSelect.value] || "";
    };
    roleSelect.addEventListener("change", updateHint);
    updateHint();
  }
});
