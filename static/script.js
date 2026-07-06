let currentConversationId = null;

async function loadConversations() {
    const response = await fetch("/conversations?page=1&limit=20");
    const data = await response.json();

    const list = document.getElementById("conversationList");
    list.innerHTML = "";

    data.conversations.forEach(conv => {
        const div = document.createElement("div");
        div.className = "conversation";
        div.innerText = conv.title;
        div.onclick = () => loadMessages(conv.id);
        list.appendChild(div);
    });
}

async function loadMessages(conversationId) {
    currentConversationId = conversationId;

    const response = await fetch(`/conversations/${conversationId}/messages?page=1&limit=20`);
    const data = await response.json();

    const chatBox = document.getElementById("chatBox");
    chatBox.innerHTML = "";

    data.messages.forEach(msg => {
        addMessageToUI(msg.role, msg.content);
    });

    chatBox.scrollTop = chatBox.scrollHeight;
}

function addMessageToUI(role, content) {
    const chatBox = document.getElementById("chatBox");

    const div = document.createElement("div");
    div.className = `message ${role}`;
    div.innerText = content;

    chatBox.appendChild(div);
    chatBox.scrollTop = chatBox.scrollHeight;
}

async function sendMessage() {
    const input = document.getElementById("messageInput");
    const content = input.value.trim();

    if (!content) return;

    addMessageToUI("user", content);
    input.value = "";

    addMessageToUI("assistant", "Thinking...");

    const response = await fetch("/messages", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            conversation_id: currentConversationId,
            content: content
        })
    });

    const data = await response.json();

    currentConversationId = data.conversation_id;

    const chatBox = document.getElementById("chatBox");
    chatBox.lastChild.remove();

    addMessageToUI("assistant", data.assistant_message.content);

    loadConversations();
}

function newChat() {
    currentConversationId = null;
    document.getElementById("chatBox").innerHTML = "";
}

document.getElementById("messageInput").addEventListener("keydown", function(event) {
    if (event.key === "Enter") {
        sendMessage();
    }
});

loadConversations();