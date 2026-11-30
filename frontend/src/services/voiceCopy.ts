export type VoiceLanguage = "en" | "hi" | "gu";
import type { Draft, Entity, Product } from "../types";

export const voiceLanguages: Array<{ code: VoiceLanguage; locale: string; nativeName: string; englishName: string }> = [
  { code: "gu", locale: "gu-IN", nativeName: "ગુજરાતી", englishName: "Gujarati" },
  { code: "hi", locale: "hi-IN", nativeName: "हिन्दी", englishName: "Hindi" },
  { code: "en", locale: "en-IN", nativeName: "English", englishName: "Indian English" },
];

const copy: Record<VoiceLanguage, Record<string, string>> = {
  gu: {
    welcome: "ઓર્બિટમાં આપનું સ્વાગત છે. વ્યવસાયમાં શું થયું તે બોલો. કંઈ સાચવતા પહેલાં અમે તમને પુષ્ટિ કરવા પૂછીશું.",
    instructions: "વ્યવસાયમાં થયેલી વેચાણ, ખરીદી, ખર્ચ અથવા ચુકવણી વિશે બોલો.", listening: "હું સાંભળું છું.",
    retry: "મને સમજાયું નહીં. ફરી બોલો અથવા લખો.", permission: "માઇક્રોફોનની પરવાનગી આપો, પછી ફરી પ્રયાસ કરો. તમે લખી પણ શકો છો.",
    unavailable: "આ બ્રાઉઝરમાં આ ભાષા માટે બોલીને ઓળખ ઉપલબ્ધ નથી. ભાષા બદલ્યા વગર લખીને પ્રયાસ કરો.",
    network: "બોલીને ઓળખ માટે નેટવર્ક ઉપલબ્ધ નથી. ફરી પ્રયાસ કરો અથવા લખો.",
    voiceUnavailable: "આ ઉપકરણમાં ગુજરાતી અવાજ ઉપલબ્ધ નથી. સૂચના વાંચો અથવા બીજા ઉપકરણનો પ્રયાસ કરો.",
    readback: "મેં આ સમજ્યું. સાચું હોય તો પુષ્ટિ કરો, સુધારો બોલો અથવા રદ કરો.",
    confirm: "હા, સાચું છે", correct: "રકમ સુધારો", cancel: "રદ કરો", askAmount: "સાચી રકમ બોલો.",
    cancelled: "વ્યવહાર રદ થયો. કંઈ સાચવાયું નથી.",
    askSaleAmount: "વેચાણની સાચી રકમ બોલો.", askPayment: "મળેલી ચુકવણીની સાચી રકમ બોલો.", askCustomer: "ગ્રાહકનું સાચું નામ બોલો.", askProduct: "ઉત્પાદનનું સાચું નામ બોલો.", askQuantity: "સાચો જથ્થો અને એકમ બોલો.", askUnit: "સાચો એકમ બોલો.",
    saved: "વ્યવહાર સાચવાયો.", failed: "વ્યવહાર સાચવી શકાયો નથી. ફરી પ્રયાસ કરો.",
    processing: "હું તપાસી રહ્યો છું.", ready: "વિગત તપાસો. સાચવતા પહેલાં પુષ્ટિ કરો.", clarification: "થોડી વધુ માહિતી આપો.", unsupported: "આ વાત હું સમજી શક્યો નહીં. ફરી બોલો અથવા લખો.",
  },
  hi: {
    welcome: "ऑर्बिट में आपका स्वागत है। अपने कारोबार में क्या हुआ, बोलें। सेव करने से पहले हम आपसे पुष्टि पूछेंगे।",
    instructions: "बिक्री, खरीद, खर्च या भुगतान के बारे में बोलें।", listening: "मैं सुन रहा हूँ।",
    retry: "मैं समझ नहीं पाया। फिर बोलें या लिखें।", permission: "माइक्रोफ़ोन की अनुमति दें और फिर कोशिश करें। आप लिख भी सकते हैं।",
    unavailable: "इस ब्राउज़र में इस भाषा की आवाज़ पहचान उपलब्ध नहीं है। भाषा बदले बिना लिखकर कोशिश करें।",
    network: "आवाज़ पहचानने के लिए नेटवर्क उपलब्ध नहीं है। फिर कोशिश करें या लिखें।",
    voiceUnavailable: "इस डिवाइस पर हिन्दी आवाज़ उपलब्ध नहीं है। निर्देश पढ़ें या दूसरा डिवाइस आज़माएँ।",
    readback: "मैंने यह समझा। सही हो तो पुष्टि करें, सुधार बोलें या रद्द करें।",
    confirm: "हाँ, सही है", correct: "राशि सुधारें", cancel: "रद्द करें", askAmount: "सही राशि बोलें।",
    cancelled: "लेन-देन रद्द हुआ। कुछ भी सेव नहीं हुआ।",
    askSaleAmount: "बिक्री की सही रकम बोलें।", askPayment: "मिली हुई रकम बोलें।", askCustomer: "ग्राहक का सही नाम बोलें।", askProduct: "सामान का सही नाम बोलें।", askQuantity: "सही मात्रा और इकाई बोलें।", askUnit: "सही इकाई बोलें।",
    saved: "लेन-देन सेव हो गया।", failed: "लेन-देन सेव नहीं हो सका। फिर कोशिश करें।",
    processing: "मैं जाँच रहा हूँ।", ready: "विवरण जाँचें। सेव करने से पहले पुष्टि करें।", clarification: "थोड़ी और जानकारी दें।", unsupported: "मैं यह नहीं समझ पाया। फिर बोलें या लिखें।",
  },
  en: {
    welcome: "Welcome to ORBIT. Tell me what happened in your business. I will ask you to confirm before saving.",
    instructions: "Speak about a sale, purchase, expense, or payment.", listening: "I am listening.",
    retry: "I did not understand. Please try again or type instead.", permission: "Allow microphone access, then try again. You can also type.",
    unavailable: "Speech recognition for this language is unavailable in this browser. Type without changing your language.",
    network: "Speech recognition network is unavailable. Try again or type instead.",
    voiceUnavailable: "An Indian English speech voice is unavailable on this device. Read the instruction or try another device.",
    readback: "I understood this. Confirm if correct, speak a correction, or cancel.",
    confirm: "Yes, correct", correct: "Correct the amount", cancel: "Cancel", askAmount: "Please say the correct amount.",
    cancelled: "The transaction was cancelled. Nothing was saved.",
    askSaleAmount: "Please say the correct sale amount.", askPayment: "Please say the payment received.", askCustomer: "Please say the correct customer name.", askProduct: "Please say the correct product name.", askQuantity: "Please say the correct quantity and unit.", askUnit: "Please say the correct unit.",
    saved: "The transaction was saved.", failed: "The transaction could not be saved. Please try again.",
    processing: "I am checking that.", ready: "Check the details. Confirm before saving.", clarification: "Please give me a little more information.", unsupported: "I could not understand that. Please try again or type instead.",
  },
};

export function voiceText(language: string, key: string): string {
  const followupCopy: Record<string, Record<string, string>> = {
    gu: {
      allocationQuestion: "આ પૈસા જૂના વેચાણ સામે છે, આગળના ઓર્ડર માટે છે કે હજી જોડવાના છે?",
      supplierAllocationQuestion: "આ પૈસા કઈ ખરીદી માટે છે?",
      salePaymentQuestion: "ગ્રાહકે પૈસા આપ્યા? બધા, થોડા કે હજી નહીં?",
      purchasePaymentQuestion: "શું તમે સપ્લાયરને પૈસા આપ્યા?",
      supplierAdvance: "આગામી ખરીદી માટે આગોતરા",
      supplierUnallocated: "હજુ કોઈ ખરીદી સાથે જોડાયેલા નથી",
      existingSale: "જૂના વેચાણ સામે (પછી જોડો)",
      existingPurchase: "જૂની ખરીદી સામે (પછી જોડો)",
    },
    hi: {
      allocationQuestion: "ये पैसे पुरानी बिक्री के हैं, आने वाले ऑर्डर के लिए हैं, या अभी जोड़ने हैं?",
      supplierAllocationQuestion: "ये पैसे किस खरीद के लिए हैं?",
      salePaymentQuestion: "क्या ग्राहक ने पैसे दिए? पूरे, कुछ, या अभी नहीं?",
      purchasePaymentQuestion: "क्या आपने सप्लायर को पैसे दिए?",
      supplierAdvance: "आने वाली खरीद के लिए अग्रिम",
      supplierUnallocated: "अभी किसी खरीद से नहीं जुड़े",
      existingSale: "पुरानी बिक्री के बदले (बाद में जोड़ें)",
      existingPurchase: "पुरानी खरीद के बदले (बाद में जोड़ें)",
    },
    en: {
      allocationQuestion: "Is this for an existing sale, a future order, or not linked yet?",
      supplierAllocationQuestion: "What is this supplier payment for?",
      salePaymentQuestion: "Did the customer pay all, part, or not yet?",
      purchasePaymentQuestion: "Did you pay the supplier?",
      supplierAdvance: "Advance for a future purchase",
      supplierUnallocated: "Not linked to a purchase yet",
      existingSale: "Against an existing sale (link it next)",
      existingPurchase: "Against an existing purchase (link it next)",
    },
  };
  if (followupCopy[language]?.[key]) return followupCopy[language][key];
  if (language === "gu" && key === "partialSpeech") return "\u0a86\u0ab5\u0abe\u0a9c \u0a85\u0a82\u0ab6\u0abf\u0a95 \u0ab0\u0ac2\u0aaa\u0ac7 \u0aae\u0ab3\u0ac0. \u0ab5\u0abf\u0a97\u0aa4 \u0aa4\u0aaa\u0abe\u0ab8\u0acb, \u0ab8\u0ac1\u0aa7\u0abe\u0ab0\u0acb, \u0aab\u0ab0\u0ac0 \u0aaa\u0acd\u0ab0\u0aaf\u0abe\u0ab8 \u0a95\u0ab0\u0acb \u0a85\u0aa5\u0ab5\u0abe \u0ab2\u0a96\u0acb.";
  if (language === "gu" && key === "interpretationFailed") return "\u0a85\u0ab5\u0abe\u0a9c \u0aae\u0ab3\u0ac0, \u0aaa\u0ab0 \u0ab5\u0acd\u0aaf\u0ab5\u0ab9\u0abe\u0ab0\u0aa8\u0ac0 \u0ab5\u0abf\u0a97\u0aa4 \u0ab8\u0aae\u0a9c\u0acd\u0aaf\u0ac1\u0a82 \u0aa8\u0aa5\u0ac0 \u0a86\u0ab5\u0acd\u0aaf\u0ac1\u0a82. \u0aae\u0ac2\u0ab3 \u0ab5\u0abe\u0a95\u0acd\u0aaf \u0a9c\u0abe\u0a82\u0a9a\u0acb \u0a85\u0aa8\u0ac7 \u0ab8\u0ac1\u0aa7\u0abe\u0ab0\u0ac0\u0aa8\u0ac7 \u0aab\u0ab0\u0ac0 \u0a9c\u0abe\u0a82\u0a9a\u0acb.";
  const captureMessages: Record<string, Record<string, string>> = {
    noSpeech: {
      gu: "\u0a85\u0ab5\u0abe\u0a9c \u0a95\u0ac7\u0ab3\u0ab5\u0abe\u0aaf\u0acb \u0aa8\u0aa5\u0ac0. \u0aae\u0abe\u0a88\u0a95\u0acd\u0ab0\u0acb\u0aab\u0acb\u0aa8 \u0ab5\u0aa1\u0ac7 \u0aab\u0ab0\u0ac0 \u0aaa\u0acd\u0ab0\u0aaf\u0abe\u0ab8 \u0a95\u0ab0\u0acb \u0a85\u0aa5\u0ab5\u0abe \u0ab2\u0a96\u0acb.",
      hi: "\u0906\u0935\u093e\u091c\u093c \u0928\u0939\u0940\u0902 \u0938\u0941\u0928\u0940 \u0917\u0908\u0964 \u092e\u093e\u0907\u0915\u094d\u0930\u094b\u092b\u093c\u094b\u0928 \u0938\u0947 \u092b\u093f\u0930 \u0915\u094b\u0936\u093f\u0936 \u0915\u0930\u0947\u0902 \u092f\u093e \u0932\u093f\u0916\u0947\u0902.",
      en: "No speech was captured. Try the microphone again or type a command.",
    },
    partialSpeech: {
      gu: "\u0906\u0935\u093e\u091c\u093c \u0905\u0902\u0936\u093f\u0915 \u0930\u0942\u092a \u0938\u0947 \u092e\u093f\u0932\u0940\u0964 \u0935\u093f\u0935\u0930\u0923 \u091c\u093e\u0902\u091a\u0947\u0902, \u0938\u0941\u0927\u093e\u0930\u0947\u0902, \u092b\u093f\u0930 \u0938\u0947 \u0915\u094b\u0936\u093f\u0936 \u0915\u0930\u0947\u0902 \u092f\u093e \u0932\u093f\u0916\u0915\u0930 \u091c\u093e\u0902\u091a\u0947\u0902.",
      hi: "\u0906\u0935\u093e\u091c\u093c \u0905\u0902\u0936\u093f\u0915 \u0930\u0942\u092a \u0938\u0947 \u092e\u093f\u0932\u0940\u0964 \u0935\u093f\u0935\u0930\u0923 \u091c\u093e\u0902\u091a\u0947\u0902, \u0938\u0941\u0927\u093e\u0930\u0947\u0902, \u092b\u093f\u0930 \u0938\u0947 \u0915\u094b\u0936\u093f\u0936 \u0915\u0930\u0947\u0902 \u092f\u093e \u0932\u093f\u0916\u0915\u0930 \u091c\u093e\u0902\u091a\u0947\u0902.",
      en: "Only part of the speech was captured. Review and edit it, retry, or type the command.",
    },
    interpretationFailed: {
      gu: "\u0906\u0935\u093e\u091c\u093c \u092e\u093f\u0932\u0940, \u092a\u0930 \u0935\u094d\u092f\u093e\u092a\u093e\u0930 \u0935\u093f\u0935\u0930\u0923 \u0938\u092e\u091d \u0928\u0939\u0940\u0902 \u0906\u092f\u093e\u0964 \u092e\u0942\u0933 \u0935\u093e\u0915\u094d\u092f \u091c\u093e\u0902\u091a\u0947\u0902 \u0914\u0930 \u0938\u0941\u0927\u093e\u0930\u0915\u0930 \u092b\u093f\u0930 \u091c\u093e\u0902\u091a\u0947\u0902.",
      hi: "\u0906\u0935\u093e\u091c\u093c \u092e\u093f\u0932\u0940, \u092a\u0930 \u0932\u0947\u0928\u0926\u0947\u0928 \u0915\u093e \u0905\u0930\u094d\u0925 \u0938\u092e\u091d \u0928\u0939\u0940\u0902 \u0906\u092f\u093e\u0964 \u092e\u0942\u0932 \u0935\u093e\u0915\u094d\u092f \u091c\u093e\u0902\u091a\u0947\u0902 \u0914\u0930 \u0938\u0941\u0927\u093e\u0930\u0915\u0930 \u092b\u093f\u0930 \u091c\u093e\u0902\u091a\u0947\u0902.",
      en: "Speech was captured, but I could not identify the transaction. Review the original sentence, edit it, and try again.",
    },
  };
  if (captureMessages[key]) return captureMessages[key][language] ?? captureMessages[key].en;
  if (key === "pendingDraft") {
    const messages: Record<string, string> = {
      gu: "\u0aaa\u0ab9\u0ac7\u0ab2\u0abe\u0a82 \u0ab9\u0abe\u0ab2\u0aa8\u0acb \u0ab5\u0acd\u0aaf\u0ab5\u0ab9\u0abe\u0ab0 \u0aaa\u0ac2\u0ab0\u0acb \u0a95\u0ab0\u0acb \u0a85\u0aa5\u0ab5\u0abe \u0ab0\u0aa6 \u0a95\u0ab0\u0acb.",
      hi: "\u092a\u0939\u0932\u0947 \u092e\u094c\u091c\u0942\u0926\u093e \u0935\u093f\u0935\u0930\u0923 \u092a\u0942\u0930\u093e \u0915\u0930\u0947\u0902 \u092f\u093e \u0930\u0926 \u0915\u0930\u0947\u0902.",
      en: "Finish or cancel the current draft before starting another transaction.",
    };
    return messages[language] ?? messages.en;
  }
  const fallback: Record<VoiceLanguage, Record<string, string>> = {
    gu: { cancelListening: "\u0ab8\u0abe\u0a82\u0aad\u0ab3\u0ab5\u0abe\u0aa8\u0ac1\u0a82 \u0aac\u0a82\u0aa7 \u0a95\u0ab0\u0acb. \u0ab9\u0a9c\u0ac1 \u0ab8\u0abe\u0a9a\u0ab5\u0acd\u0aaf\u0ac1\u0a82 \u0aa8\u0aa5\u0ac0.", voiceUnavailable: "\u0a86 \u0a89\u0aaa\u0a95\u0ab0\u0aa3\u0aae\u0abe\u0a82 \u0a97\u0ac1\u0a9c\u0ab0\u0abe\u0aa4\u0ac0 \u0ab5\u0acb\u0a87\u0ab8 \u0aa8\u0aa5\u0ac0. \u0ab2\u0a96\u0abe\u0aaf\u0ac7\u0ab2\u0ac1\u0a82 \u0ab5\u0abe\u0a82\u0a9a\u0acb.", draftUpdated: "\u0ab5\u0abf\u0a97\u0aa4 \u0aac\u0aa6\u0ab2\u0abe\u0a88 \u0a9b\u0ac7. \u0ab8\u0abe\u0a9a\u0ac1\u0a82 \u0ab9\u0acb\u0aaf \u0aa4\u0acb \u0aab\u0ab0\u0ac0 \u0aaa\u0ac1\u0ab7\u0acd\u0a9f\u0abf \u0a95\u0ab0\u0acb.", allocationQuestion: "\u0a86 \u0ab0\u0a95\u0aae \u0a86\u0a97\u0ab3\u0aa8\u0ac0 \u0ab5\u0ac7\u0a9a\u0abe\u0aa3 \u0aae\u0abe\u0a9f\u0ac7 \u0a85\u0a97\u0acd\u0ab0\u0abf\u0aae \u0a9b\u0ac7, \u0a95\u0ac7 \u0ab9\u0a9c\u0ac1 \u0a95\u0acb\u0a88 \u0ab5\u0ac7\u0a9a\u0abe\u0aa3 \u0ab8\u0abe\u0aa5\u0ac7 \u0a9c\u0acb\u0aa1\u0abe\u0a88 \u0aa8\u0aa5\u0ac0?", chooseReceipt: "\u0a95\u0ac3\u0aaa\u0abe \u0a86 \u0ab0\u0a95\u0aae \u0a95\u0ac7\u0ab5\u0ac0 \u0ab0\u0ac0\u0aa4\u0ac7 \u0aa8\u0acb\u0a82\u0aa7\u0ab5\u0ab5\u0ac0 \u0a9b\u0ac7 \u0aa4\u0ac7 \u0aaa\u0ab8\u0a82\u0aa6 \u0a95\u0ab0\u0acb.", advance: "\u0a86\u0a97\u0ab3\u0aa8\u0ac0 \u0ab5\u0ac7\u0a9a\u0abe\u0aa3 \u0aae\u0abe\u0a9f\u0ac7 \u0a85\u0a97\u0acd\u0ab0\u0abf\u0aae", unallocated: "\u0ab9\u0a9c\u0ac1 \u0a95\u0acb\u0a88 \u0ab5\u0ac7\u0a9a\u0abe\u0aa3 \u0ab8\u0abe\u0aa5\u0ac7 \u0a9c\u0acb\u0aa1\u0abe\u0aaf\u0ac7\u0ab2\u0ac0 \u0aa8\u0aa5\u0ac0", completeDetails: "\u0a95\u0ac3\u0aaa\u0abe \u0aac\u0ac0\u0a9c\u0ac0 \u0ab5\u0abf\u0a97\u0aa4 \u0aaa\u0ac2\u0ab0\u0ac0 \u0a95\u0ab0\u0acb." },
    hi: { cancelListening: "\u0938\u0941\u0928\u0928\u093e \u092c\u0902\u0926 \u0915\u093f\u092f\u093e\u0964 \u0905\u092d\u0940 \u0915\u0941\u091b \u0938\u0947\u0935 \u0928\u0939\u0940\u0902 \u0939\u0941\u0906\u0964", voiceUnavailable: "\u0907\u0938 \u0909\u092a\u0915\u0930\u0923 \u092a\u0930 \u0939\u093f\u0902\u0926\u0940 \u0906\u0935\u093e\u091c\u093c \u0928\u0939\u0940\u0902 \u0939\u0948\u0964 \u0915\u0943\u092a\u092f\u093e \u0932\u093f\u0916\u093e \u0939\u0941\u0906 \u092a\u0922\u093c\u0947\u0902\u0964", draftUpdated: "\u0935\u093f\u0935\u0930\u0923 \u092c\u0926\u0932 \u0917\u092f\u093e \u0939\u0948. \u0920\u0940\u0915 \u0939\u094b \u0924\u094b \u092b\u093f\u0930 \u0938\u0947 \u092a\u0941\u0937\u094d\u091f\u093f \u0915\u0930\u0947\u0902.", allocationQuestion: "\u092f\u0939 \u092a\u0948\u0938\u093e \u0905\u0917\u0932\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0915\u0947 \u0932\u093f\u090f \u0905\u0917\u094d\u0930\u093f\u092e \u0939\u0948, \u092f\u093e \u0905\u092d\u0940 \u0915\u093f\u0938\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0938\u0947 \u0928\u0939\u0940\u0902 \u091c\u0941\u0921\u093c\u093e \u0939\u0948?", chooseReceipt: "\u0915\u0943\u092a\u092f\u093e \u091a\u0941\u0928\u0947\u0902 \u0915\u093f \u0907\u0938 \u092a\u0948\u0938\u0947 \u0915\u094b \u0915\u0948\u0938\u0947 \u0932\u093f\u0916\u0928\u093e \u0939\u0948.", advance: "\u0905\u0917\u0932\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0915\u0947 \u0932\u093f\u090f \u0905\u0917\u094d\u0930\u093f\u092e", unallocated: "\u0905\u092d\u0940 \u0915\u093f\u0938\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0938\u0947 \u0928\u0939\u0940\u0902 \u091c\u0941\u0921\u093c\u093e", completeDetails: "\u0915\u0943\u092a\u092f\u093e \u0926\u093f\u0916\u093e\u0908 \u0917\u0908 \u092c\u093e\u0915\u0940 \u091c\u093e\u0928\u0915\u093e\u0930\u0940 \u091a\u0941\u0928\u0947\u0902." },
    en: { cancelListening: "Listening cancelled. Nothing was submitted.", voiceUnavailable: "A matching speech voice is unavailable on this device. Read the message or try another device.", draftUpdated: "The draft was updated. Review it again before confirming.", allocationQuestion: "Is this money an advance for a future sale, or is it not linked to a sale yet?", chooseReceipt: "Choose how to record this money.", advance: "Advance for a future sale", unallocated: "Not linked to a sale yet", completeDetails: "Please complete the remaining details." },
  };
  return copy[language as VoiceLanguage]?.[key] ?? fallback[language as VoiceLanguage]?.[key] ?? key;
}

const voiceUiCopy: Record<VoiceLanguage, Record<string, string>> = {
  gu: { start: "\u0aae\u0abe\u0a88\u0a95\u0acd\u0ab0\u0acb\u0aab\u0acb\u0aa8\u0aa5\u0ac0 \u0aac\u0acb\u0ab2\u0acb", stop: "\u0ab8\u0abe\u0a82\u0aad\u0ab3\u0ab5\u0abe\u0aa8\u0ac1\u0a82 \u0aac\u0a82\u0aa7 \u0a95\u0ab0\u0acb", language: "\u0aad\u0abe\u0ab7\u0abe", type: "\u0a85\u0aa5\u0ab5\u0abe \u0ab2\u0a96\u0acb", review: "\u0ab5\u0abf\u0a97\u0aa4 \u0aa4\u0aaa\u0abe\u0ab8\u0acb", working: "\u0aa4\u0aaa\u0abe\u0ab8\u0ac0 \u0ab0\u0ab9\u0acd\u0aaf\u0abe \u0a9b\u0ac0\u0a8f...", speaker: "\u0ab8\u0ac2\u0a9a\u0aa8\u0abe \u0ab8\u0abe\u0a82\u0aad\u0ab3\u0acb", retry: "\u0aab\u0ab0\u0ac0 \u0aaa\u0acd\u0ab0\u0aaf\u0abe\u0ab8 \u0a95\u0ab0\u0acb", original: "\u0a93\u0ab3\u0a96\u0abe\u0aaf\u0ac7\u0ab2\u0ac1\u0a82 \u0aae\u0ac2\u0ab3 \u0ab5\u0abe\u0a95\u0acd\u0aaf" },
  hi: { start: "\u092e\u093e\u0907\u0915\u094d\u0930\u094b\u092b\u093c\u094b\u0928 \u0938\u0947 \u092c\u094b\u0932\u0947\u0902", stop: "\u0938\u0941\u0928\u0928\u093e \u0930\u094b\u0915\u0947\u0902", language: "\u092d\u093e\u0937\u093e", type: "\u092f\u093e \u0932\u093f\u0916\u0947\u0902", review: "\u0935\u093f\u0935\u0930\u0923 \u091c\u093e\u0902\u091a\u0947\u0902", working: "\u091c\u093e\u0902\u091a \u0915\u0930 \u0930\u0939\u093e \u0939\u0942\u0901...", speaker: "\u0938\u0942\u091a\u0928\u093e \u0938\u0941\u0928\u0947\u0902", retry: "\u092b\u093f\u0930 \u0938\u0947 \u0915\u094b\u0936\u093f\u0936 \u0915\u0930\u0947\u0902", original: "\u092a\u0939\u091a\u093e\u0928\u093e \u0917\u092f\u093e \u092e\u0942\u0932 \u0935\u093e\u0915\u094d\u092f" },
  en: { start: "Start voice entry", stop: "Stop listening", language: "Language", type: "Or type your command", review: "Review details", working: "Checking...", speaker: "Hear instructions", retry: "Try again", original: "Original recognized transcript" },
};

export function voiceUiText(language: string, key: string): string {
  return voiceUiCopy[language as VoiceLanguage]?.[key] ?? voiceUiCopy.en[key] ?? key;
}

export function transactionReadback(language: string, intent: string, amount: number | undefined, party?: string): string {
  const formatted = amount == null ? "" : new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(amount / 100);
  const templates: Record<VoiceLanguage, Record<string, string>> = {
    gu: { SALE: `${party ?? ""} ?? ${formatted} ???????? ??? ??????.`, PURCHASE: `${party ?? ""} ?????? ${formatted} ???????? ??? ???????.`, EXPENSE: `??????? ???? ${formatted} ??????.`, CUSTOMER_RECEIPT: `${party ?? ""} ?????? ${formatted} ?????? ?????.`, SUPPLIER_PAYMENT: `${party ?? ""} ?? ${formatted} ?????? ?????.` },
    hi: { SALE: `${party ?? ""} ?? ${formatted} ????? ?? ????? ?????`, PURCHASE: `${party ?? ""} ?? ${formatted} ????? ?? ????? ??????`, EXPENSE: `????? ?? ???? ${formatted} ??????`, CUSTOMER_RECEIPT: `${party ?? ""} ?? ${formatted} ????? ?????`, SUPPLIER_PAYMENT: `${party ?? ""} ?? ${formatted} ????? ????` },
    en: { SALE: `Sold goods worth ${formatted} rupees to ${party ?? ""}.`, PURCHASE: `Bought goods worth ${formatted} rupees from ${party ?? ""}.`, EXPENSE: `Shop expense of ${formatted} rupees.`, CUSTOMER_RECEIPT: `Received ${formatted} rupees from ${party ?? ""}.`, SUPPLIER_PAYMENT: `Paid ${formatted} rupees to ${party ?? ""}.` },
  };
  return templates[language as VoiceLanguage]?.[intent] ?? "";
}

export function buildDraftSummary(language: string, draft: Draft, customers: Entity[], suppliers: Entity[], products: Product[]): string {
  const fields = draft.fields;
  const lang = (language in { en: 1, hi: 1, gu: 1 } ? language : "en") as VoiceLanguage;
  const isSale = draft.intent === "SALE";
  const isPurchase = draft.intent === "PURCHASE";
  const partyId = fields.customer_id ?? fields.supplier_id;
  const party = fields.proposed_customer?.name ?? fields.proposed_supplier?.name
    ?? customers.concat(suppliers).find((entity) => entity.id === partyId)?.name
    ?? fields.counterparty_candidate?.name ?? "";
  const item = fields.items?.[0];
  const product = fields.proposed_product?.name ?? products.find((candidate) => candidate.id === item?.product_id)?.name ?? "";
  const unit = fields.proposed_product?.unit_label ?? products.find((candidate) => candidate.id === item?.product_id)?.unit_label ?? "";
  const milli = fields.proposed_product?.quantity_milli ?? item?.quantity_milli;
  const quantity = milli == null ? "" : new Intl.NumberFormat("en-IN", { maximumFractionDigits: 3 }).format(milli / 1000);
  const money = (paise?: number) => paise == null ? "" : new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(paise / 100);
  const currencyWord = lang === "hi" ? "\u0930\u0941\u092a\u092f\u0947" : lang === "gu" ? "\u0ab0\u0ac2\u0aaa\u0abf\u0aaf\u0abe" : "rupees";
  const totalPaise = fields.total_paise ?? fields.amount_paise;
  const total = money(totalPaise);
  const date = fields.business_date ?? "";
  const labels = {
    en: { sale: "Goods sold", purchase: "Goods bought", expense: "Shop expense", receipt: "Received", paid: "Money paid", customer: "Customer", supplier: "Supplier", total: "Total", date: "Date", missingParty: "party name needed", missingAmount: "amount needs confirmation", missingDate: "date needs confirmation", product: "product not stated", quantity: "quantity not stated", unknownSale: "Please say whether the customer paid, and how much.", unknownPurchase: "Please say whether you paid the supplier, and how much.", unpaid: "No money received yet.", paidFull: "Paid in full.", part: "Received", due: "still due", ask: "Confirm, correct the details, or cancel." },
    hi: { sale: "\u0938\u093e\u092e\u093e\u0928 \u092c\u0947\u091a\u093e", purchase: "\u0938\u093e\u092e\u093e\u0928 \u0916\u0930\u0940\u0926\u093e", expense: "\u0926\u0941\u0915\u093e\u0928 \u0915\u093e \u0916\u0930\u094d\u091a", receipt: "\u092a\u0948\u0938\u0947 \u0906\u090f", paid: "\u092a\u0948\u0938\u0947 \u0926\u093f\u090f", customer: "\u0917\u094d\u0930\u093e\u0939\u0915", supplier: "\u0938\u092a\u094d\u0932\u093e\u092f\u0930", total: "\u0915\u0941\u0932", date: "\u0924\u093e\u0930\u0940\u0916", missingParty: "\u092a\u093e\u0930\u094d\u091f\u0940 \u0915\u093e \u0928\u093e\u092e \u092c\u0924\u093e\u090f\u0901", missingAmount: "\u0930\u0915\u092e \u0915\u0940 \u092a\u0941\u0937\u094d\u091f\u093f \u091a\u093e\u0939\u093f\u090f", missingDate: "\u0924\u093e\u0930\u0940\u0916 \u0915\u0940 \u092a\u0941\u0937\u094d\u091f\u093f \u091a\u093e\u0939\u093f\u090f", product: "\u0938\u093e\u092e\u093e\u0928 \u0915\u093e \u0928\u093e\u092e \u092c\u0924\u093e\u090f\u0901", quantity: "\u092e\u093e\u0924\u094d\u0930\u093e \u092c\u0924\u093e\u090f\u0901", unknownSale: "\u092c\u0924\u093e\u090f\u0901 \u0915\u093f \u0917\u094d\u0930\u093e\u0939\u0915 \u0928\u0947 \u092a\u0948\u0938\u0947 \u0926\u093f\u090f \u092f\u093e \u0928\u0939\u0940\u0902, \u0914\u0930 \u0915\u093f\u0924\u0928\u0947", unknownPurchase: "\u092c\u0924\u093e\u090f\u0901 \u0915\u093f \u0906\u092a\u0928\u0947 \u0938\u092a\u094d\u0932\u093e\u092f\u0930 \u0915\u094b \u092a\u0948\u0938\u0947 \u0926\u093f\u090f \u092f\u093e \u0928\u0939\u0940\u0902, \u0914\u0930 \u0915\u093f\u0924\u0928\u0947", unpaid: "\u0905\u092d\u0940 \u092a\u0948\u0938\u0947 \u0928\u0939\u0940\u0902 \u092e\u093f\u0932\u0947", paidFull: "\u092a\u0942\u0930\u0947 \u092a\u0948\u0938\u0947 \u092e\u093f\u0932\u0947", part: "\u092e\u093f\u0932\u0947", due: "\u092c\u093e\u0915\u0940 \u0939\u0948", ask: "\u0920\u0940\u0915 \u0939\u094b \u0924\u094b \u092a\u0941\u0937\u094d\u091f\u093f \u0915\u0930\u0947\u0902, \u0938\u0941\u0927\u093e\u0930\u0947\u0902 \u092f\u093e \u0930\u0926\u094d\u0926 \u0915\u0930\u0947\u0902" },
    gu: { sale: "\u0ab8\u0abe\u0aae\u0abe\u0aa8 \u0ab5\u0ac7\u0a9a\u0acd\u0aaf\u0acb", purchase: "\u0ab8\u0abe\u0aae\u0abe\u0aa8 \u0a96\u0ab0\u0ac0\u0aa6\u0acd\u0aaf\u0acb", expense: "\u0aa6\u0ac1\u0a95\u0abe\u0aa8\u0aa8\u0acb \u0a96\u0ab0\u0acd\u0a9a", receipt: "\u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0ab5\u0acd\u0aaf\u0abe", paid: "\u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe", customer: "\u0a97\u0acd\u0ab0\u0abe\u0ab9\u0a95", supplier: "\u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0aaf\u0ab0", total: "\u0a95\u0ac1\u0ab2", date: "\u0aa4\u0abe\u0ab0\u0ac0\u0a96", missingParty: "\u0aaa\u0abe\u0ab0\u0acd\u0a9f\u0ac0\u0aa8\u0ac1\u0a82 \u0aa8\u0abe\u0aae \u0a9c\u0aa3\u0abe\u0ab5\u0acb", missingAmount: "\u0ab0\u0a95\u0aae\u0aa8\u0ac0 \u0aaa\u0ac1\u0ab7\u0acd\u0a9f\u0abf \u0a9c\u0ab0\u0ac2\u0ab0\u0ac0 \u0a9b\u0ac7", missingDate: "\u0aa4\u0abe\u0ab0\u0ac0\u0a96\u0aa8\u0ac0 \u0aaa\u0ac1\u0ab7\u0acd\u0a9f\u0abf \u0a9c\u0ab0\u0ac2\u0ab0\u0ac0 \u0a9b\u0ac7", product: "\u0ab8\u0abe\u0aae\u0abe\u0aa8\u0aa8\u0ac1\u0a82 \u0aa8\u0abe\u0aae \u0a9c\u0aa3\u0abe\u0ab5\u0acb", quantity: "\u0a9c\u0aa5\u0acd\u0aa5\u0acb \u0a9c\u0aa3\u0abe\u0ab5\u0acb", unknownSale: "\u0a97\u0acd\u0ab0\u0abe\u0ab9\u0a95\u0ac7 \u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe \u0a95\u0ac7 \u0aa8\u0ab9\u0ac0\u0a82 \u0a85\u0aa8\u0ac7 \u0a95\u0ac7\u0a9f\u0ab2\u0abe \u0aa4\u0ac7 \u0a95\u0ab9\u0acb", unknownPurchase: "\u0aa4\u0aae\u0ac7 \u0ab8\u0aaa\u0acd\u0ab2\u0abe\u0aaf\u0ab0\u0aa8\u0ac7 \u0aaa\u0ac8\u0ab8\u0abe \u0a86\u0aaa\u0acd\u0aaf\u0abe \u0a95\u0ac7 \u0aa8\u0ab9\u0ac0\u0a82 \u0a85\u0aa8\u0ac7 \u0a95\u0ac7\u0a9f\u0ab2\u0abe \u0a95\u0ab9\u0acb", unpaid: "\u0ab9\u0a9c\u0ac1 \u0aaa\u0ac8\u0ab8\u0abe \u0aae\u0ab3\u0acd\u0aaf\u0abe \u0aa8\u0aa5\u0ac0", paidFull: "\u0aaa\u0ac2\u0ab0\u0abe \u0aaa\u0ac8\u0ab8\u0abe \u0aae\u0ab3\u0acd\u0aaf\u0abe", part: "\u0aae\u0ab3\u0acd\u0aaf\u0abe", due: "\u0aac\u0abe\u0a95\u0ac0 \u0a9b\u0ac7", ask: "\u0aac\u0ab0\u0abe\u0aac\u0ab0 \u0ab9\u0acb\u0aaf \u0aa4\u0acb \u0aaa\u0ac1\u0ab7\u0acd\u0a9f\u0abf \u0a95\u0ab0\u0acb, \u0ab8\u0ac1\u0aa7\u0abe\u0ab0\u0acb \u0a85\u0aa5\u0ab5\u0abe \u0ab0\u0aa6 \u0a95\u0ab0\u0acb" },
  }[lang];
  const isKnownPayment = fields.sale_payment_confirmed === true || fields.payment_received_paise != null;
  if (isSale || isPurchase) {
    const paid = isSale ? fields.payment_received_paise : fields.payment_made_paise;
    const confirmed = isSale ? isKnownPayment : fields.purchase_payment_confirmed === true || fields.payment_made_paise != null;
    const paymentText = !confirmed ? (isSale ? labels.unknownSale : labels.unknownPurchase)
      : paid === 0 ? labels.unpaid
        : paid == null ? (isSale ? labels.unknownSale : labels.unknownPurchase)
          : paid === totalPaise ? labels.paidFull
            : `${labels.part} \u20b9${money(paid)} ${currencyWord}; \u20b9${money(Math.max(0, (totalPaise ?? 0) - paid))} ${currencyWord} ${labels.due}.`;
    const action = isSale ? labels.sale : labels.purchase;
    const partyLabel = isSale ? labels.customer : labels.supplier;
    return `${action}. ${partyLabel}: ${party || labels.missingParty}. ${product || labels.product}${quantity ? `, ${quantity} ${unit}` : `, ${labels.quantity}`}. ${labels.total}: \u20b9${total || labels.missingAmount} ${currencyWord}. ${paymentText} ${labels.date}: ${date || labels.missingDate}. ${labels.ask}`;
  }
  if (draft.intent === "CUSTOMER_RECEIPT") {
    const allocation = fields.unallocated_classification === "ADVANCE"
      ? (lang === "en" ? "Advance for a future order." : lang === "hi" ? "\u0906\u0928\u0947 \u0935\u093e\u0932\u0947 \u0911\u0930\u094d\u0921\u0930 \u0915\u0947 \u0932\u093f\u090f \u0905\u0917\u094d\u0930\u093f\u092e." : "\u0906\u0935\u0928\u093e\u0930\u093e \u0911\u0930\u094d\u0921\u0930 \u092e\u093e\u091f\u0947 \u0906\u0917\u094b\u0924\u0930\u0941\u0902.")
      : fields.unallocated_classification === "UNALLOCATED"
        ? (lang === "en" ? "Not linked to a sale yet." : lang === "hi" ? "\u0905\u092d\u0940 \u0915\u093f\u0938\u0940 \u092c\u093f\u0915\u094d\u0930\u0940 \u0938\u0947 \u0928\u0939\u0940\u0902 \u091c\u0941\u0921\u093c\u093e." : "\u0939\u091c\u0940 \u0915\u094b\u0908 \u0935\u0947\u091a\u093e\u0923 \u0938\u093e\u0925\u0947 \u091c\u094b\u0921\u093e\u092f\u0947\u0932 \u0928\u0925\u0940.")
        : (lang === "en" ? "Say whether this is for an existing sale, a future order, or not linked yet." : lang === "hi" ? "\u092c\u0924\u093e\u090f\u0901: \u092a\u0941\u0930\u093e\u0928\u0947 \u092c\u093f\u0932 \u0915\u0947 \u0932\u093f\u090f, \u0906\u0928\u0947 \u0935\u093e\u0932\u0947 \u0911\u0930\u094d\u0921\u0930 \u0915\u0947 \u0932\u093f\u090f, \u092f\u093e \u0905\u092d\u0940 \u091c\u094b\u0921\u093c\u0928\u093e \u0939\u0948." : "\u091c\u0923\u093e\u0935\u094b: \u091c\u0942\u0928\u093e \u0935\u0947\u091a\u093e\u0923, \u0906\u0935\u0928\u093e\u0930\u093e \u0911\u0930\u094d\u0921\u0930 \u0915\u0947 \u0939\u091c\u0940 \u0928\u0939\u0940\u0902 \u091c\u094b\u0921\u093e\u092f\u0947\u0932.");
    return `${labels.receipt}: ${party || labels.missingParty}, \u20b9${money(fields.amount_paise) || labels.missingAmount} ${currencyWord}, ${date || labels.missingDate}. ${allocation} ${labels.ask}`;
  }
  if (draft.intent === "SUPPLIER_PAYMENT") return `${labels.paid}: ${party || labels.missingParty}, \u20b9${money(fields.amount_paise) || labels.missingAmount} ${currencyWord}, ${date || labels.missingDate}. ${labels.ask}`;
  return `${labels.expense}: ${fields.description || labels.product}, \u20b9${total || labels.missingAmount} ${currencyWord}, ${date || labels.missingDate}. ${labels.ask}`;
}
