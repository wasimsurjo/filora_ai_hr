<script setup>
import { ref } from "vue";
import axios from "axios";
import config from '../../config.json'

const userMessage = ref("");
const messages = ref([]);
const isLoading = ref(false);
const endpoint = config.FILORA_API_URL;
console.log(endpoint);
const selectedFiles = ref([]);

const sendMessage = async () => {
  if (!userMessage.value.trim()) return;

  const newMessage = { sender: "user", text: userMessage.value };
  messages.value.push(newMessage);

  isLoading.value = true;

  try {
    const response = await axios.post(endpoint, {
      message: userMessage.value,
    });

    messages.value.push({ sender: "bot", text: response.data.reply });
  } catch (error) {
    console.error("Error sending message:", error);
    messages.value.push({ sender: "bot", text: "Error: Unable to connect to the chatbot." });
  }

  isLoading.value = false;
  userMessage.value = "";
};

const uploadFiles = async () => {
  if (selectedFiles.value.length === 0) return;

  isLoading.value = true;

  const formData = new FormData();
  selectedFiles.value.forEach(file => {
    formData.append('files', file);
  });

  try {
    const response = await axios.post(`${endpoint}/process_cvs`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    });

    messages.value.push({ sender: "bot", text: "Files processed successfully." });
    console.log(response.data);
  } catch (error) {
    console.error("Error uploading files:", error);
    messages.value.push({ sender: "bot", text: "Error: Unable to process files." });
  }

  isLoading.value = false;
  selectedFiles.value = [];
};
</script>

<template>
  <div class="chat-container">
    <h2>Filora AI HR</h2>
    <div class="chat-box">
      <div v-for="(msg, index) in messages" :key="index" :class="['message', msg.sender]">
        <span>{{ msg.sender === "user" ? "You: " : "Filora: " }}{{ msg.text }}</span>
      </div>
      <div v-if="isLoading" class="message bot">Filora is thinking...</div>
    </div>

    <div class="input-box">
      <input v-model="userMessage" @keyup.enter="sendMessage" placeholder="Type your message..." />
      <button @click="sendMessage">Send</button>
    </div>

    <div class="file-upload">
      <input type="file" multiple @change="e => selectedFiles.value = Array.from(e.target.files)" />
      <button @click="uploadFiles">Upload CVs</button>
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

.file-upload {
  margin-top: 10px;
}
</style>
