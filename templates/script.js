// Dashboard click
function openDashboard() {
    alert("Opening Dashboard...");
}

// Attendance click
function openAttendance() {
    alert("Opening Attendance...");
}

// Students click
function openStudents() {
    alert("Opening Students...");
}

// Reports click
function openReports() {
    alert("Opening Reports...");
}

// Logout
function logout() {
    alert("Logging out...");
}

// Attach events after page loads
window.onload = function () {
    document.getElementById("admin.html").onclick = openDashboard;
    document.getElementById("").onclick = openAttendance;
    document.getElementById("studentsBtn").onclick = openStudents;
    document.getElementById("reportsBtn").onclick = openReports;
    document.getElementById("logoutBtn").onclick = logout;
};