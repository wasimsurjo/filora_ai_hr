<script setup>
import { ref, onMounted } from "vue";
import axios from "axios";

const API_BASE_URL = "http://127.0.0.1:8000";
const userMessage = ref("");
const messages = ref([]);
const isLoading = ref(false);
const contextId = ref(null);

// Get initial welcome message
onMounted(async () => {
  try {
    const response = await axios.get(`${API_BASE_URL}/`);
    messages.value.push({ 
      sender: "bot", 
      text: response.data.message 
    });
  } catch (error) {
    console.error("Error getting welcome message:", error);
  }
});

const sendMessage = async () => {
  if (!userMessage.value.trim()) return;

  const newMessage = { sender: "user", text: userMessage.value };
  messages.value.push(newMessage);

  isLoading.value = true;

  try {
    const response = await axios.post(`${API_BASE_URL}/chat`, {
      message: userMessage.value,
      context_id: contextId.value
    });

    messages.value.push({ 
      sender: "bot", 
      text: response.data.reply 
    });
    
    // Store context for next message
    contextId.value = response.data.context_id;
  } catch (error) {
    console.error("Error sending message:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Sorry, I encountered an error. Please try again." 
    });
  }

  isLoading.value = false;
  userMessage.value = "";
};
</script>

<template>
  <div class="chat-container">
    <h2>Ziya Chatbot</h2>
    <div class="chat-box">
      <div v-for="(msg, index) in messages" :key="index" :class="['message', msg.sender]">
        <span>{{ msg.sender === "user" ? "You: " : "Ziya: " }}{{ msg.text }}</span>
      </div>
      <div v-if="isLoading" class="message bot">Filora is thinking...</div>
    </div>

    <div class="input-box">
      <input v-model="userMessage" @keyup.enter="sendMessage" placeholder="Type your message..." />
      <button @click="sendMessage">Send</button>
    </div>
  </div>
</template>

<style scoped>
.chat-container {
  width: 400px;
  margin: auto;
  padding: 20px;
  border-radius: 10px;
  background: #f9f9f9;
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.1);
}

h2 {
  text-align: center;
}

.chat-box {
  height: 300px;
  overflow-y: auto;
  padding: 10px;
  border: 1px solid #ddd;
  background: white;
  border-radius: 5px;
  margin-bottom: 10px;
}

.message {
  padding: 5px 10px;
  margin: 5px 0;
  border-radius: 5px;
}

.user {
  background: #d1e7ff;
  text-align: right;
}

.bot {
  background: #e2e2e2;
  text-align: left;
}

.input-box {
  display: flex;
  gap: 10px;
}

input {
  flex: 1;
  padding: 10px;
  border: 1px solid #ccc;
  border-radius: 5px;
}

button {
  padding: 10px 15px;
  background: #007bff;
  color: white;
  border: none;
  border-radius: 5px;
  cursor: pointer;
}

button:hover {
  background: #0056b3;
}
</style>
