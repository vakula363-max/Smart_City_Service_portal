const API_BASE = "http://localhost:5000/api";

function getUser() {
  const raw = localStorage.getItem("scp_user");
  return raw ? JSON.parse(raw) : null;
}

function setUser(user) {
  localStorage.setItem("scp_user", JSON.stringify(user));
}

function logout() {
  localStorage.removeItem("scp_user");
  window.location.href = "index.html";
}

function requireRole(roles) {
  const user = getUser();
  if (!user || !roles.includes(user.role)) {
    window.location.href = "login.html";
    return null;
  }
  return user;
}

function showMsg(el, text, type = "info") {
  el.textContent = text;
  el.className = "msg " + type;
  el.style.display = "block";
}

function badgeClass(text) {
  return (text || "").replace(/\s+/g, "");
}

function renderNavbar(activePage) {
  const user = getUser();
  const nav = document.getElementById("nav");
  if (!nav) return;

  let links = "";
  if (!user) {
    links = `<a href="login.html">Login</a><a href="register.html">Register</a>`;
  } else if (user.role === "citizen") {
    links = `<a href="citizen_dashboard.html">Dashboard</a>
             <a href="submit_complaint.html">New Complaint</a>
             <a href="#" onclick="logout()">Logout (${user.name})</a>`;
  } else if (user.role === "officer") {
    links = `<a href="officer_dashboard.html">Officer Dashboard</a>
             <a href="#" onclick="logout()">Logout (${user.name})</a>`;
  } else if (user.role === "admin") {
    links = `<a href="admin_dashboard.html">Admin Dashboard</a>
             <a href="#" onclick="logout()">Logout (${user.name})</a>`;
  }
  nav.innerHTML = links;
}

function injectChatbot() {
  const div = document.createElement("div");
  div.className = "chatbot-box";
  div.innerHTML = `
    <div class="chatbot-header" onclick="toggleChatbot()">💬 City Assistant</div>
    <div class="chatbot-body" id="chatbotBody"></div>
    <div class="chatbot-input" id="chatbotInput">
      <input type="text" id="chatbotText" placeholder="Ask a question..." onkeydown="if(event.key==='Enter') sendChat()"/>
      <button onclick="sendChat()">Send</button>
    </div>
  `;
  document.body.appendChild(div);
}

function toggleChatbot() {
  document.getElementById("chatbotBody").classList.toggle("open");
  document.getElementById("chatbotInput").classList.toggle("open");
}

async function sendChat() {
  const input = document.getElementById("chatbotText");
  const text = input.value.trim();
  if (!text) return;
  const body = document.getElementById("chatbotBody");
  body.innerHTML += `<div class="chatbot-msg user">${text}</div>`;
  input.value = "";
  body.scrollTop = body.scrollHeight;

  try {
    const res = await fetch(`${API_BASE}/chatbot`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text }),
    });
    const data = await res.json();
    body.innerHTML += `<div class="chatbot-msg bot">${data.reply}</div>`;
    body.scrollTop = body.scrollHeight;
  } catch (e) {
    body.innerHTML += `<div class="chatbot-msg bot">Sorry, I couldn't reach the server. Is the backend running?</div>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  injectChatbot();
});
