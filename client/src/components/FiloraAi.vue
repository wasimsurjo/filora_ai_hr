<script setup>
import { ref, onMounted, nextTick, computed } from "vue";
import axios from "axios";
import config from '../../config.json';

// State management
const userMessage = ref("");
const messages = ref([]);
const isLoading = ref(false);
const endpoint = config.FILORA_API_URL;
const selectedFiles = ref([]);
const processedCVs = ref([]);
const contextId = ref("");
const selectedCVIds = ref([]);
const showUploadInterface = ref(false);
const currentMode = ref("chat"); // chat, search, compare, match
const chatBoxRef = ref(null);

// Advanced search options
const searchOptions = ref({
  skills: [],
  currentSkill: ""
});

// Job matching options
const jobRequirements = ref({
  required_skills: [],
  preferred_skills: [],
  min_experience: 0,
  education_level: ""
});

// Fetch the list of processed CVs on component mount
onMounted(async () => {
  try {
    await fetchCVList();
    messages.value.push({ 
      sender: "bot", 
      text: "Hello! I'm Filora, your AI HR assistant. I can help you analyze CVs, search for candidates with specific skills, compare candidates, and match them against job requirements. Type /help to see available commands." 
    });
  } catch (error) {
    console.error("Error initializing:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "I'm having trouble connecting to the server. Please check your connection and try again." 
    });
  }
});

// Scroll to bottom of chat when new messages arrive
const scrollToBottom = async () => {
  await nextTick();
  if (chatBoxRef.value) {
    chatBoxRef.value.scrollTop = chatBoxRef.value.scrollHeight;
  }
};

// Fetch the list of processed CVs
const fetchCVList = async () => {
  try {
    const response = await axios.get(`${endpoint}/list_cvs`);
    processedCVs.value = response.data.cvs || [];
    return processedCVs.value;
  } catch (error) {
    console.error("Error fetching CV list:", error);
    return [];
  }
};

// Process user input based on current mode
const processUserInput = async () => {
  if (!userMessage.value.trim()) return;

  switch (currentMode.value) {
    case "chat":
      await sendMessage();
      break;
    case "search":
      await handleSearchCommand();
      break;
    case "compare":
      currentMode.value = "chat";
      break;
    case "match":
      await handleMatchCommand();
      break;
    default:
      await sendMessage();
  }
};

// Send a message to the chatbot
const sendMessage = async () => {
  if (!userMessage.value.trim()) return;

  // Check for special commands
  if (userMessage.value.startsWith("/")) {
    await handleCommands();
    return;
  }

  const newMessage = { sender: "user", text: userMessage.value };
  messages.value.push(newMessage);
  await scrollToBottom();

  isLoading.value = true;

  try {
    // Use the chat endpoint with selected CVs
    const response = await axios.post(`${endpoint}/chat`, {
      message: userMessage.value,
      context_id: contextId.value,
      cv_ids: selectedCVIds.value
    });

    messages.value.push({ 
      sender: "bot", 
      text: response.data.response || response.data.message 
    });
    contextId.value = response.data.context_id; // Store context for follow-up questions
  } catch (error) {
    console.error("Error sending message:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "I'm having trouble connecting to the server. Please check your connection and try again." 
    });
  }

  isLoading.value = false;
  userMessage.value = "";
  await scrollToBottom();
};

// Handle special commands
const handleCommands = async () => {
  const command = userMessage.value.split(" ")[0].toLowerCase();
  
  messages.value.push({ sender: "user", text: userMessage.value });
  await scrollToBottom();
  
  userMessage.value = "";
  
  switch (command) {
    case "/help":
      showHelp();
      break;
    case "/list":
      await listCVs();
      break;
    case "/select":
      await handleSelectCommand();
      break;
    case "/search":
      enterSearchMode();
      break;
    case "/compare":
      await enterCompareMode();
      break;
    case "/match":
      enterMatchMode();
      break;
    case "/query":
      await handleQueryCommand();
      break;
    case "/delete":
      await handleDeleteCommand();
      break;
    case "/clear":
      clearChat();
      break;
    case "/upload":
      toggleUploadInterface();
      break;
    case "/details":
      await handleDetailsCommand();
      break;
    default:
      messages.value.push({ 
        sender: "bot", 
        text: "Unknown command. Type /help to see available commands." 
      });
  }
  
  await scrollToBottom();
};

// Toggle file upload interface
const toggleUploadInterface = () => {
  showUploadInterface.value = !showUploadInterface.value;
  if (!showUploadInterface.value) {
    selectedFiles.value = [];
  }
};

// Show help message with available commands
const showHelp = () => {
  const helpText = `
Available commands:

/help - Show this help message
/list - List all processed CVs
/select [id1 id2...] - Select CVs for analysis
/search - Search for candidates by skills
/compare - Compare selected candidates
/match - Match candidates against job requirements
/query [question] - Ask a question about selected CVs
/details [id] - View detailed information about a specific CV
/delete [id] - Delete a CV
/clear - Clear chat history
/upload - Upload and process CV files
  `;
  
  messages.value.push({ sender: "bot", text: helpText });
};

// List all processed CVs
const listCVs = async () => {
  try {
    const cvs = await fetchCVList();
    
    if (cvs.length === 0) {
      messages.value.push({ 
        sender: "bot", 
        text: "No CVs have been processed yet. Use the upload button or /upload command to process CVs." 
      });
      return;
    }
    
    let listText = "Processed CVs:\n\n";
    cvs.forEach(cv => {
      listText += `- ${cv.name} (ID: ${cv.id})\n`;
    });
    
    messages.value.push({ sender: "bot", text: listText });
  } catch (error) {
    console.error("Error listing CVs:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Error retrieving CV list. Please try again." 
    });
  }
};

// Handle select command to select CVs for analysis
const handleSelectCommand = async () => {
  const parts = userMessage.value.split(" ");
  
  if (parts.length < 2) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please specify CV IDs to select. Format: /select id1 id2 ..." 
    });
    return;
  }
  
  const cvIds = parts.slice(1);
  const validIds = [];
  const invalidIds = [];
  const selectedNames = [];
  
  // Verify that the IDs exist
  const cvs = await fetchCVList();
  
  cvIds.forEach(id => {
    const cv = cvs.find(cv => cv.id === id);
    if (cv) {
      validIds.push(id);
      selectedNames.push(cv.name);
    } else {
      invalidIds.push(id);
    }
  });
  
  // Update selected CVs
  selectedCVIds.value = validIds;
  
  let responseText = "";
  
  if (validIds.length > 0) {
    responseText += `Selected ${validIds.length} CVs: ${selectedNames.join(", ")}\n`;
  }
  
  if (invalidIds.length > 0) {
    responseText += `Could not find CVs with these IDs: ${invalidIds.join(", ")}`;
  }
  
  messages.value.push({ sender: "bot", text: responseText });
};

// Enter search mode to find candidates by skills
const enterSearchMode = () => {
  currentMode.value = "search";
  searchOptions.value.skills = [];
  
  messages.value.push({ 
    sender: "bot", 
    text: "Enter skills to search for, one at a time. Type 'done' when finished or 'cancel' to exit." 
  });
};

const handleSearchCommand = async () => {
  const input = userMessage.value.trim().toLowerCase();
  
  messages.value.push({ sender: "user", text: userMessage.value });
  await scrollToBottom();
  
  if (input === "cancel") {
    currentMode.value = "chat";
    messages.value.push({ sender: "bot", text: "Search cancelled." });
  } else if (input === "done") {
    if (searchOptions.value.skills.length === 0) {
      messages.value.push({ 
        sender: "bot", 
        text: "No skills specified. Search cancelled." 
      });
    } else {
      await searchBySkills();
    }
    currentMode.value = "chat";
  } else {
    searchOptions.value.skills.push(input);
    messages.value.push({ 
      sender: "bot", 
      text: `Added skill: ${input}\nEnter another skill or type 'done' when finished.` 
    });
  }
  
  userMessage.value = "";
  await scrollToBottom();
};

// Search CVs by skills
const searchBySkills = async () => {
  if (searchOptions.value.skills.length === 0) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please specify at least one skill to search for." 
    });
    return;
  }

  isLoading.value = true;
  messages.value.push({ 
    sender: "bot", 
    text: `Searching for candidates with skills: ${searchOptions.value.skills.join(", ")}` 
  });
  await scrollToBottom();

  try {
    const response = await axios.post(`${endpoint}/search_by_skills`, {
      skills: searchOptions.value.skills,
      cv_ids: selectedCVIds.value.length > 0 ? selectedCVIds.value : undefined
    });

    let resultMessage = "Search results:\n\n";
    if (response.data.results.length === 0) {
      resultMessage += "No matching candidates found.";
    } else {
      response.data.results.forEach(result => {
        resultMessage += `- ${result.name}: ${result.match_percentage.toFixed(1)}% match\n`;
        resultMessage += `  ID: ${result.cv_id}\n`;
        resultMessage += `  Matched skills: ${result.matched_skills.join(", ")}\n\n`;
      });
    }

    messages.value.push({ sender: "bot", text: resultMessage });
  } catch (error) {
    console.error("Error searching by skills:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Error searching for candidates. Please try again." 
    });
  }

  isLoading.value = false;
  await scrollToBottom();
};

// Enter compare mode to compare selected candidates
const enterCompareMode = async () => {
  if (selectedCVIds.value.length < 2) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please select at least two CVs to compare using /select command first." 
    });
    return;
  }
  
  await compareCandidates();
};

// Compare selected candidates
const compareCandidates = async () => {
  if (selectedCVIds.value.length < 2) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please select at least two CVs to compare using /select command first." 
    });
    return;
  }

  isLoading.value = true;
  
  // Get names of selected candidates
  const selectedNames = processedCVs.value
    .filter(cv => selectedCVIds.value.includes(cv.id))
    .map(cv => cv.name);
  
  messages.value.push({ 
    sender: "bot", 
    text: `Comparing candidates: ${selectedNames.join(", ")}` 
  });
  await scrollToBottom();

  try {
    const response = await axios.post(`${endpoint}/compare_candidates`, selectedCVIds.value);
    
    // Format the comparison results
    let resultMessage = "Candidate Comparison:\n\n";
    
    // Experience comparison
    resultMessage += "Experience:\n";
    for (const [candidate, years] of Object.entries(response.data.experience_comparison || {})) {
      resultMessage += `- ${candidate}: ${years} years\n`;
    }
    
    // Education comparison
    resultMessage += "\nEducation:\n";
    for (const [level, candidates] of Object.entries(response.data.education_comparison || {})) {
      resultMessage += `- ${level}: ${candidates.join(", ")}\n`;
    }
    
    // Skill comparison
    resultMessage += "\nSkills:\n";
    for (const [skill, candidates] of Object.entries(response.data.skill_comparison || {})) {
      resultMessage += `- ${skill}: ${candidates.join(", ")}\n`;
    }

    messages.value.push({ sender: "bot", text: resultMessage });
  } catch (error) {
    console.error("Error comparing candidates:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Error comparing candidates. Please try again." 
    });
  }

  isLoading.value = false;
  await scrollToBottom();
};

// Enter job matching mode
const enterMatchMode = () => {
  currentMode.value = "match";
  jobRequirements.value = {
    required_skills: [],
    preferred_skills: [],
    min_experience: 0,
    education_level: ""
  };
  
  messages.value.push({ 
    sender: "bot", 
    text: "Let's match candidates against job requirements.\n\nFirst, enter required skills one by one. Type 'next' when done with required skills." 
  });
};

// Handle job matching mode input
const handleMatchCommand = async () => {
  const input = userMessage.value.trim().toLowerCase();
  
  messages.value.push({ sender: "user", text: userMessage.value });
  await scrollToBottom();
  
  if (input === "cancel") {
    currentMode.value = "chat";
    messages.value.push({ sender: "bot", text: "Job matching cancelled." });
    return;
  }
  
  // Step 1: Collecting required skills
  if (jobRequirements.value.required_skills.length === 0 || 
      (jobRequirements.value.required_skills.length > 0 && input !== "next")) {
    if (input === "next") {
      if (jobRequirements.value.required_skills.length === 0) {
        messages.value.push({ 
          sender: "bot", 
          text: "Please specify at least one required skill." 
        });
        userMessage.value = "";
        return;
      }
      messages.value.push({ 
        sender: "bot", 
        text: "Now enter preferred skills one by one. Type 'next' when done with preferred skills." 
      });
    } else {
      jobRequirements.value.required_skills.push(input);
      messages.value.push({ 
        sender: "bot", 
        text: `Added required skill: ${input}\nEnter another required skill or type 'next' to continue.` 
      });
    }
  } 
  // Step 2: Collecting preferred skills
  else if (jobRequirements.value.preferred_skills.length === 0 || 
           (jobRequirements.value.preferred_skills.length > 0 && input !== "next")) {
    if (input === "next") {
      messages.value.push({ 
        sender: "bot", 
        text: "Enter minimum years of experience required (number only):" 
      });
    } else {
      jobRequirements.value.preferred_skills.push(input);
      messages.value.push({ 
        sender: "bot", 
        text: `Added preferred skill: ${input}\nEnter another preferred skill or type 'next' to continue.` 
      });
    }
  } 
  // Step 3: Getting minimum experience
  else if (jobRequirements.value.min_experience === 0) {
    const years = parseInt(input);
    if (isNaN(years) || years < 0) {
      messages.value.push({ 
        sender: "bot", 
        text: "Please enter a valid number for years of experience." 
      });
    } else {
      jobRequirements.value.min_experience = years;
      messages.value.push({ 
        sender: "bot", 
        text: `Set minimum experience to ${years} years.\n\nFinally, enter required education level (High School, Associate, Bachelor, Master, PhD) or type 'none' for no requirement:` 
      });
    }
  } 
  // Step 4: Getting education level
  else {
    if (input !== "none") {
      const validLevels = ["high school", "associate", "bachelor", "master", "phd"];
      if (!validLevels.includes(input)) {
        messages.value.push({ 
          sender: "bot", 
          text: "Please enter a valid education level (High School, Associate, Bachelor, Master, PhD) or 'none'." 
        });
        userMessage.value = "";
        return;
      }
      jobRequirements.value.education_level = input.charAt(0).toUpperCase() + input.slice(1);
    }
    
    // All requirements collected, perform the match
    await matchJob();
    currentMode.value = "chat";
  }
  
  userMessage.value = "";
  await scrollToBottom();
};

// Match candidates against job requirements
const matchJob = async () => {
  if (jobRequirements.value.required_skills.length === 0) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please specify at least one required skill." 
    });
    return;
  }

  isLoading.value = true;
  
  let reqText = `Required skills: ${jobRequirements.value.required_skills.join(", ")}`;
  let prefText = jobRequirements.value.preferred_skills.length > 0 ? 
    `\nPreferred skills: ${jobRequirements.value.preferred_skills.join(", ")}` : "";
  let expText = `\nMinimum experience: ${jobRequirements.value.min_experience} years`;
  let eduText = jobRequirements.value.education_level ? 
    `\nEducation level: ${jobRequirements.value.education_level}` : "";
  
  messages.value.push({ 
    sender: "bot", 
    text: `Matching candidates against job requirements:\n${reqText}${prefText}${expText}${eduText}` 
  });
  await scrollToBottom();

  try {
    const response = await axios.post(`${endpoint}/match_job`, {
      requirements: jobRequirements.value,
      cv_ids: selectedCVIds.value.length > 0 ? selectedCVIds.value : undefined
    });
    
    let resultMessage = "Job Matching Results:\n\n";
    if (response.data.matches.length === 0) {
      resultMessage += "No matching candidates found.";
    } else {
      response.data.matches.forEach(match => {
        resultMessage += `- ${match.name}: ${match.overall_match.toFixed(1)}% overall match\n`;
        resultMessage += `  ID: ${match.cv_id}\n`;
        resultMessage += `  Required skills: ${match.required_skills_match.toFixed(1)}%, Preferred: ${match.preferred_skills_match.toFixed(1)}%\n`;
        resultMessage += `  Experience match: ${match.experience_match ? "Yes" : "No"}, Education match: ${match.education_match ? "Yes" : "No"}\n`;
        resultMessage += `  Matched required skills: ${match.matched_required_skills.join(", ")}\n`;
        if (match.matched_preferred_skills.length) {
          resultMessage += `  Matched preferred skills: ${match.matched_preferred_skills.join(", ")}\n`;
        }
        resultMessage += "\n";
      });
    }

    messages.value.push({ sender: "bot", text: resultMessage });
  } catch (error) {
    console.error("Error matching job:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Error matching candidates against job requirements. Please try again." 
    });
  }

  isLoading.value = false;
  await scrollToBottom();
};

// Handle query command to query selected CVs
const handleQueryCommand = async () => {
  const parts = userMessage.value.split(" ");
  
  if (parts.length < 2) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please specify a query. Format: /query your question here" 
    });
    return;
  }
  
  if (selectedCVIds.value.length === 0) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please select at least one CV using /select command first." 
    });
    return;
  }
  
  const query = parts.slice(1).join(" ");
  
  messages.value.push({ sender: "user", text: query });
  await scrollToBottom();
  
  isLoading.value = true;

  try {
    const response = await axios.post(`${endpoint}/chat`, {
      message: query,
      context_id: contextId.value,
      cv_ids: selectedCVIds.value
    });
    
    messages.value.push({ sender: "bot", text: response.data.response });
    contextId.value = response.data.context_id; // Store context for follow-up questions
  } catch (error) {
    console.error("Error querying CVs:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Error querying CVs. Please try again." 
    });
  }

  isLoading.value = false;
  await scrollToBottom();
};

// Handle delete command to delete a CV
const handleDeleteCommand = async () => {
  const parts = userMessage.value.split(" ");
  
  if (parts.length < 2) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please specify a CV ID to delete. Format: /delete cv_id" 
    });
    return;
  }
  
  const cvId = parts[1];
  
  isLoading.value = true;
  
  try {
    const response = await axios.delete(`${endpoint}/cv/${cvId}`);
    messages.value.push({ sender: "bot", text: response.data.message });
    
    // Remove from selected CVs if present
    selectedCVIds.value = selectedCVIds.value.filter(id => id !== cvId);
    
    // Refresh the CV list
    await fetchCVList();
  } catch (error) {
    console.error("Error deleting CV:", error);
    messages.value.push({ 
      sender: "bot", 
      text: "Error deleting CV. Please check the ID and try again." 
    });
  }
  
  isLoading.value = false;
};

// Clear chat history
const clearChat = () => {
  messages.value = [{
    sender: "bot",
    text: "Chat history cleared. How can I help you today?"
  }];
};

// Upload and process CV files
const uploadFiles = async () => {
  if (selectedFiles.value.length === 0) return;

  isLoading.value = true;
  messages.value.push({ 
    sender: "bot", 
    text: `Processing ${selectedFiles.value.length} file(s)...` 
  });
  await scrollToBottom();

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

    // Update the list of processed CVs
    await fetchCVList();

    // Show detailed processing results for each CV
    let resultMessage = "Files processed successfully:\n\n";
    
    response.data.forEach((cv, index) => {
      const name = cv.personal_info?.names?.[0] || `Candidate ${index + 1}`;
      const cvId = cv.cv_id || `cv_${index + 1}`;
      
      resultMessage += `## ${name} (ID: ${cvId})\n\n`;
      
      // Personal Information
      resultMessage += "### Personal Information\n";
      if (cv.personal_info) {
        resultMessage += `- Name: ${cv.personal_info.names?.[0] || "N/A"}\n`;
        resultMessage += `- Email: ${cv.personal_info.email || "N/A"}\n`;
        resultMessage += `- Phone: ${cv.personal_info.phone || "N/A"}\n\n`;
      } else {
        resultMessage += "No personal information found.\n\n";
      }
      
      // Education
      resultMessage += "### Education\n";
      if (cv.education && cv.education.length > 0) {
        cv.education.forEach(edu => {
          resultMessage += `- ${edu.degree || "Degree N/A"} at ${edu.institution || "Institution N/A"}\n`;
          if (edu.period) resultMessage += `  Period: ${edu.period}\n`;
        });
        resultMessage += "\n";
      } else {
        resultMessage += "No education information found.\n\n";
      }
      
      // Work Experience
      resultMessage += "### Work Experience\n";
      if (cv.work_experience && cv.work_experience.length > 0) {
        cv.work_experience.forEach(exp => {
          resultMessage += `- ${exp.position || "Position N/A"} at ${exp.company || "Company N/A"}\n`;
          if (exp.period) resultMessage += `  Period: ${exp.period}\n`;
        });
        resultMessage += "\n";
      } else {
        resultMessage += "No work experience information found.\n\n";
      }
      
      // Skills
      resultMessage += "### Skills\n";
      if (cv.skills) {
        const skillCategories = [
          { name: "Technical Skills", key: "technical" },
          { name: "Soft Skills", key: "soft_skills" },
          { name: "Languages", key: "languages" },
          { name: "Tools", key: "tools" },
          { name: "Frameworks", key: "frameworks" },
          { name: "Databases", key: "databases" }
        ];
        
        let hasSkills = false;
        skillCategories.forEach(category => {
          if (cv.skills[category.key] && cv.skills[category.key].length > 0) {
            resultMessage += `- ${category.name}: ${cv.skills[category.key].join(", ")}\n`;
            hasSkills = true;
          }
        });
        
        if (!hasSkills) {
          resultMessage += "No skills information found.\n";
        }
      } else {
        resultMessage += "No skills information found.\n";
      }
      resultMessage += "\n";
      
      // Projects
      resultMessage += "### Projects\n";
      if (cv.projects && cv.projects.length > 0) {
        cv.projects.forEach(project => {
          resultMessage += `- ${project}\n`;
        });
        resultMessage += "\n";
      } else {
        resultMessage += "No projects information found.\n\n";
      }
      
      // Certifications
      resultMessage += "### Certifications\n";
      if (cv.certifications && cv.certifications.length > 0) {
        cv.certifications.forEach(cert => {
          resultMessage += `- ${cert}\n`;
        });
        resultMessage += "\n";
      } else {
        resultMessage += "No certifications information found.\n\n";
      }
      
      resultMessage += "---\n\n";
    });
    
    resultMessage += "Use `/details [cv_id]` to view full details of a specific CV.";
    
    messages.value.push({ sender: "bot", text: resultMessage });
    showUploadInterface.value = false;
  } catch (error) {
    console.error("Error uploading files:", error);
    messages.value.push({ 
      sender: "bot", 
      text: `Error processing files: ${error.response?.data?.detail || error.message}. Please try again.` 
    });
  }

  isLoading.value = false;
  selectedFiles.value = [];
  await scrollToBottom();
};

// Format message text with line breaks
const formatMessage = (text) => {
  // Convert markdown headings
  text = text.replace(/^### (.*$)/gim, '<h3>$1</h3>');
  text = text.replace(/^## (.*$)/gim, '<h2>$1</h2>');
  
  // Convert markdown lists
  text = text.replace(/^\s*- (.*$)/gim, '<li>$1</li>');
  text = text.replace(/<\/li>\n<li>/g, '</li><li>');
  text = text.replace(/(<li>.*<\/li>)/gs, '<ul>$1</ul>');
  
  // Convert line breaks (do this last)
  text = text.replace(/\n/g, '<br>');
  
  return text;
};

// Computed property to determine if we're in a special mode
const isSpecialMode = computed(() => {
  return currentMode.value !== "chat";
});

// Get the current mode display text
const modeDisplayText = computed(() => {
  switch (currentMode.value) {
    case "search":
      return "SKILL SEARCH MODE";
    case "compare":
      return "COMPARE MODE";
    case "match":
      return "JOB MATCHING MODE";
    default:
      return "";
  }
});

const handleDetailsCommand = async () => {
  const parts = userMessage.value.split(" ");
  
  if (parts.length < 2) {
    messages.value.push({ 
      sender: "bot", 
      text: "Please specify a CV ID to view details. Format: /details cv_id" 
    });
    return;
  }
  
  const cvId = parts[1];
  await handleCVDetails(cvId);
};

const handleCVDetails = async (cvId) => {
  isLoading.value = true;
  
  try {
    const response = await axios.get(`${endpoint}/cv/${cvId}`);
    const cv = response.data;
    
    let detailedSummary = `## CV Details for ${cv.personal_info?.names?.[0] || "Candidate"}\n\n`;
    
    // Personal Information
    detailedSummary += "### Personal Information\n";
    if (cv.personal_info) {
      detailedSummary += `- Name: ${cv.personal_info.names?.[0] || "N/A"}\n`;
      detailedSummary += `- Email: ${cv.personal_info.email || "N/A"}\n`;
      detailedSummary += `- Phone: ${cv.personal_info.phone || "N/A"}\n\n`;
    } else {
      detailedSummary += "No personal information found.\n\n";
    }
    
    // Education
    detailedSummary += "### Education\n";
    if (cv.education && cv.education.length > 0) {
      cv.education.forEach(edu => {
        if (edu.institution || edu.degree) {
          detailedSummary += `- ${edu.degree || ""} at ${edu.institution || ""}\n`;
          if (edu.period) detailedSummary += `  Period: ${edu.period}\n`;
          if (edu.gpa) detailedSummary += `  GPA: ${edu.gpa}\n`;
          detailedSummary += "\n";
        }
      });
    } else {
      detailedSummary += "No education information found.\n\n";
    }
    
    // Work Experience
    detailedSummary += "### Work Experience\n";
    if (cv.work_experience && cv.work_experience.length > 0) {
      cv.work_experience.forEach(exp => {
        detailedSummary += `- ${exp.position || "Position N/A"} at ${exp.company || "Company N/A"}\n`;
        if (exp.period) detailedSummary += `  Period: ${exp.period}\n`;
        if (exp.location) detailedSummary += `  Location: ${exp.location}\n`;
        
        if (exp.responsibilities && exp.responsibilities.length > 0) {
          detailedSummary += "  Responsibilities:\n";
          exp.responsibilities.forEach(resp => {
            detailedSummary += `  - ${resp}\n`;
          });
        }
        
        if (exp.achievements && exp.achievements.length > 0) {
          detailedSummary += "  Achievements:\n";
          exp.achievements.forEach(ach => {
            detailedSummary += `  - ${ach}\n`;
          });
        }
        detailedSummary += "\n";
      });
    } else {
      detailedSummary += "No work experience information found.\n\n";
    }
    
    // Skills
    detailedSummary += "### Skills\n";
    if (cv.skills) {
      const skillCategories = [
        { name: "Technical Skills", key: "technical" },
        { name: "Soft Skills", key: "soft_skills" },
        { name: "Languages", key: "languages" },
        { name: "Tools", key: "tools" },
        { name: "Frameworks", key: "frameworks" },
        { name: "Databases", key: "databases" }
      ];
      
      let hasSkills = false;
      skillCategories.forEach(category => {
        if (cv.skills[category.key] && cv.skills[category.key].length > 0) {
          detailedSummary += `- ${category.name}: ${cv.skills[category.key].join(", ")}\n`;
          hasSkills = true;
        }
      });
      
      if (!hasSkills) {
        detailedSummary += "No skills information found.\n";
      }
    } else {
      detailedSummary += "No skills information found.\n";
    }
    detailedSummary += "\n";
    
    // Projects
    if (cv.projects && cv.projects.length > 0) {
      detailedSummary += "### Projects\n";
      cv.projects.forEach(project => {
        detailedSummary += `- ${project}\n`;
      });
      detailedSummary += "\n";
    }
    
    // Certifications
    if (cv.certifications && cv.certifications.length > 0) {
      detailedSummary += "### Certifications\n";
      cv.certifications.forEach(cert => {
        detailedSummary += `- ${cert}\n`;
      });
      detailedSummary += "\n";
    }
    
    messages.value.push({
      sender: "bot",
      text: detailedSummary
    });
    
  } catch (error) {
    console.error("Error fetching CV details:", error);
    messages.value.push({
      sender: "bot",
      text: `Error fetching CV details: ${error.response?.data?.detail || error.message}. Please check the CV ID and try again.`
    });
  }
  
  isLoading.value = false;
  await scrollToBottom();
};
</script>

<template>
  <div class="chat-container">
    <header class="chat-header">
      <h1>Filora AI HR</h1>
      <div class="selected-cvs" v-if="selectedCVIds.length > 0">
        <span>{{ selectedCVIds.length }} CV(s) selected</span>
      </div>
    </header>
    
    <!-- Mode indicator -->
    <div class="mode-indicator" v-if="isSpecialMode">
      <span>{{ modeDisplayText }}</span>
    </div>
    
    <!-- Chat Box -->
    <div class="chat-box" ref="chatBoxRef">
      <div v-for="(msg, index) in messages" :key="index" :class="['message', msg.sender]">
        <div class="message-header">
          <span v-if="msg.sender === 'user'" class="user-label">You</span>
          <span v-else class="bot-label">Filora</span>
        </div>
        <div class="message-content" v-html="formatMessage(msg.text)"></div>
      </div>
      <div v-if="isLoading" class="message bot">
        <div class="message-header">
          <span class="bot-label">Filora</span>
        </div>
        <div class="message-content">
          <div class="typing-indicator">
            <span></span>
            <span></span>
            <span></span>
          </div>
        </div>
      </div>
    </div>

    <!-- File Upload Interface -->
    <div class="upload-interface" v-if="showUploadInterface">
      <div class="upload-area">
        <input 
          type="file" 
          id="cv-upload" 
          multiple 
          @change="e => selectedFiles = Array.from(e.target.files)" 
          accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"
        />
        <label for="cv-upload" class="upload-label">
          <span v-if="selectedFiles.length === 0">Select CV files</span>
          <span v-else>{{ selectedFiles.length }} file(s) selected</span>
        </label>
        <button 
          class="upload-button" 
          @click="uploadFiles" 
          :disabled="isLoading || selectedFiles.length === 0"
        >
          Process Files
        </button>
        <button class="cancel-button" @click="showUploadInterface = false">
          Cancel
        </button>
      </div>
      <div class="selected-files" v-if="selectedFiles.length > 0">
        <div v-for="(file, index) in selectedFiles" :key="index" class="file-item">
          {{ file.name }}
        </div>
      </div>
    </div>

    <!-- Message Input -->
    <div class="input-area">
      <div class="input-actions">
        <button 
          class="action-button upload-icon" 
          @click="toggleUploadInterface" 
          title="Upload CVs"
        >
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">
            <path d="M11 14.9V16.5C11 16.7761 11.2239 17 11.5 17H12.5C12.7761 17 13 16.7761 13 16.5V14.9H16.4C16.7314 14.9 17 14.6314 17 14.3V12.7C17 12.3686 16.7314 12.1 16.4 12.1H13V7.5C13 7.22386 12.7761 7 12.5 7H11.5C11.2239 7 11 7.22386 11 7.5V12.1H7.6C7.26863 12.1 7 12.3686 7 12.7V14.3C7 14.6314 7.26863 14.9 7.6 14.9H11Z" fill="currentColor"/>
            <path d="M12 22C6.47715 22 2 17.5228 2 12C2 6.47715 6.47715 2 12 2C17.5228 2 22 6.47715 22 12C22 17.5228 17.5228 22 12 22ZM12 20C16.4183 20 20 16.4183 20 12C20 7.58172 16.4183 4 12 4C7.58172 4 4 7.58172 4 12C4 16.4183 7.58172 20 12 20Z" fill="currentColor"/>
          </svg>
        </button>
      </div>
      <textarea 
        v-model="userMessage" 
        @keydown.enter.prevent="processUserInput"
        placeholder="Type a message or command (try /help)..."
        :disabled="isLoading"
        rows="1"
      ></textarea>
      <button 
        class="send-button" 
        @click="processUserInput" 
        :disabled="isLoading || !userMessage.trim()"
      >
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">
          <path d="M3.5 1.3457C3.58425 1.3457 3.66714 1.36699 3.74096 1.4076L22.2034 11.562C22.4454 11.695 22.5337 11.9991 22.4006 12.241C22.3549 12.3241 22.2865 12.3925 22.2034 12.4382L3.74096 22.5925C3.499 22.7256 3.19497 22.6374 3.06189 22.3954C3.02129 22.3216 3 22.2387 3 22.1544V1.8457C3 1.56956 3.22386 1.3457 3.5 1.3457Z" fill="currentColor"/>
        </svg>
      </button>
    </div>
    
    <!-- Command help tooltip -->
    <div class="command-help">
      <span>Type /help for available commands</span>
    </div>
  </div>
</template>

<style scoped>
.chat-container {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 900px;
  margin: 0 auto;
  background-color: #f5f7fb;
  border-radius: 10px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
  overflow: hidden;
  position: relative;
}

.chat-header {
  background-color: #4a6fa5;
  color: white;
  padding: 15px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  z-index: 10;
}

.chat-header h1 {
  margin: 0;
  font-size: 1.5rem;
  font-weight: 600;
}

.selected-cvs {
  background-color: rgba(255, 255, 255, 0.2);
  padding: 5px 10px;
  border-radius: 15px;
  font-size: 0.8rem;
}

.mode-indicator {
  background-color: #ff7043;
  color: white;
  text-align: center;
  padding: 8px;
  font-weight: bold;
  font-size: 0.9rem;
  letter-spacing: 1px;
  z-index: 5;
}

.chat-box {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 15px;
  scroll-behavior: smooth;
}

.message {
  max-width: 80%;
  padding: 12px 16px;
  border-radius: 12px;
  animation: fadeIn 0.3s ease;
  word-break: break-word;
}

.message.user {
  align-self: flex-end;
  background-color: #4a6fa5;
  color: white;
  border-bottom-right-radius: 4px;
}

.message.bot {
  align-self: flex-start;
  background-color: white;
  color: #333;
  border-bottom-left-radius: 4px;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.05);
}

.message-header {
  margin-bottom: 5px;
  font-size: 0.8rem;
  opacity: 0.8;
}

.message-content {
  line-height: 1.5;
}

.typing-indicator {
  display: flex;
  align-items: center;
  gap: 5px;
}

.typing-indicator span {
  width: 8px;
  height: 8px;
  background-color: #ccc;
  border-radius: 50%;
  display: inline-block;
  animation: typing 1s infinite ease-in-out;
}

.typing-indicator span:nth-child(1) {
  animation-delay: 0s;
}

.typing-indicator span:nth-child(2) {
  animation-delay: 0.2s;
}

.typing-indicator span:nth-child(3) {
  animation-delay: 0.4s;
}

.upload-interface {
  background-color: white;
  border-top: 1px solid #e0e0e0;
  padding: 15px;
  animation: slideUp 0.3s ease;
  z-index: 20;
}

.upload-area {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}

.upload-area input[type="file"] {
  display: none;
}

.upload-label {
  background-color: #f0f2f5;
  padding: 8px 15px;
  border-radius: 5px;
  cursor: pointer;
  flex: 1;
  text-align: center;
  border: 1px dashed #ccc;
  transition: all 0.2s;
  min-height: 20px;
}

.upload-label:hover {
  background-color: #e8eaed;
  border-color: #4a6fa5;
}

.upload-button, .cancel-button {
  padding: 8px 15px;
  border: none;
  border-radius: 5px;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.2s;
}

.upload-button {
  background-color: #4a6fa5;
  color: white;
}

.upload-button:hover:not(:disabled) {
  background-color: #3d5d8a;
}

.upload-button:disabled {
  background-color: #a0b4cc;
  cursor: not-allowed;
}

.cancel-button {
  background-color: #f0f2f5;
  color: #333;
}

.cancel-button:hover {
  background-color: #e8eaed;
}

.selected-files {
  margin-top: 15px;
  max-height: 150px;
  overflow-y: auto;
}

.file-item {
  background-color: #f0f2f5;
  padding: 8px 12px;
  border-radius: 5px;
  margin-bottom: 5px;
  font-size: 0.9rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.input-area {
  display: flex;
  padding: 15px;
  background-color: white;
  border-top: 1px solid #e0e0e0;
  align-items: center;
  gap: 10px;
  z-index: 10;
}

.input-actions {
  display: flex;
  gap: 5px;
}

.action-button {
  background: none;
  border: none;
  color: #4a6fa5;
  cursor: pointer;
  padding: 5px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.2s;
}

.action-button:hover {
  background-color: #f0f2f5;
}

.action-button svg {
  width: 20px;
  height: 20px;
}

textarea {
  flex: 1;
  border: 1px solid #e0e0e0;
  border-radius: 20px;
  padding: 10px 15px;
  resize: none;
  min-height: 24px;
  max-height: 120px;
  line-height: 1.5;
  font-family: inherit;
  font-size: 0.95rem;
  outline: none;
  transition: border-color 0.2s;
  overflow-y: auto;
}

textarea:focus {
  border-color: #4a6fa5;
}

.send-button {
  background: none;
  border: none;
  color: #4a6fa5;
  cursor: pointer;
  padding: 5px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.send-button:hover:not(:disabled) {
  background-color: #f0f2f5;
}

.send-button:disabled {
  color: #ccc;
  cursor: not-allowed;
}

.send-button svg {
  width: 24px;
  height: 24px;
}

.command-help {
  text-align: center;
  padding: 8px;
  background-color: #f0f2f5;
  color: #666;
  font-size: 0.8rem;
  border-top: 1px solid #e0e0e0;
}

@keyframes typing {
  0%, 100% {
    transform: translateY(0);
    opacity: 0.5;
  }
  50% {
    transform: translateY(-5px);
    opacity: 1;
  }
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* Responsive adjustments */
@media (max-width: 768px) {
  .chat-container {
    height: 100vh;
    max-width: 100%;
    border-radius: 0;
  }
  
  .message {
    max-width: 90%;
  }
  
  .upload-area {
    flex-direction: column;
    align-items: stretch;
  }
  
  .upload-label, .upload-button, .cancel-button {
    width: 100%;
  }
}
</style>
