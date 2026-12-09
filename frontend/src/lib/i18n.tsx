'use client';

import React, { createContext, useContext, useState, useEffect } from 'react';

export type Language = 'en' | 'mr';

const translations: Record<Language, Record<string, string>> = {
  en: {
    'nav.dashboard': 'Dashboard Pulse',
    'nav.employees': 'Employee Audit Roster',
    'nav.roster_requests': 'Roster Upload & Requests',
    'nav.billing': 'Employee Credits',
    'nav.sign_out': 'Sign Out',
    'nav.hr_analytics': 'HR Compliance Analytics',
    'nav.admin_ops': 'Administration & Operations',
    'header.add_employees': 'Add Employees',
    'header.subtitle': 'Statutory PoSH Compliance & Audit System',
    'header.return_hub': 'Return to Hub',
    'dashboard.welcome_prefix': 'Welcome to',
    'dashboard.welcome_suffix': 'PoSH Sensitization & Compliance Workspace',
    'dashboard.welcome_desc':
      'Corporate monitoring under the Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013. Monitor employee progress, live webinars, and maintain audit records.',
    'kpi.total_employees': 'Number of Employees / Learners',
    'kpi.completion_rate': 'Completion Rate',
    'kpi.assessment_rate': 'Assessment Success Rate',
    'credits.title': 'Employee User Credits',
    'credits.request_btn': 'Request Credits (Notify Super Admin & Partner)',
    'credits.sample_csv': 'Sample CSV Template',
    'credits.upload_tab': 'Upload CSV Roster',
    'credits.add_emp_tab': 'Add Employee Request',
    'credits.history_tab': 'Request History',
    'webinars.title': 'Live Sensitization Webinars & Automated Reminders',
    'webinars.live_box': 'Live Webinars',
    'webinars.reminders_box': 'Reminders to Complete the Training',
    'webinars.mail_to_list': 'Mail All Employees',
    'webinars.send_now': 'Send Now',
  },
  mr: {
    'nav.dashboard': 'डॅशबोर्ड सारांश',
    'nav.employees': 'कर्मचारी ऑडिट यादी',
    'nav.roster_requests': 'रोस्टर अपलोड आणि विनंत्या',
    'nav.billing': 'कर्मचारी क्रेडिट्स',
    'nav.sign_out': 'साइन आउट',
    'nav.hr_analytics': 'एचआर अनुपालन विश्लेषण',
    'nav.admin_ops': 'प्रशासन आणि ऑपरेशन्स',
    'header.add_employees': 'कर्मचारी जोडा',
    'header.subtitle': 'वैधानिक PoSH अनुपालन आणि ऑडिट प्रणाली',
    'header.return_hub': 'हबवर परत जा',
    'dashboard.welcome_prefix': 'स्वागत आहे —',
    'dashboard.welcome_suffix': 'PoSH जनजागृती आणि अनुपालन कार्यक्षेत्र',
    'dashboard.welcome_desc':
      'कामाच्या ठिकाणी महिलांचा लैंगिक छळ (प्रतिबंध, मनाई आणि निवारण) कायदा, २०१३ अंतर्गत कॉर्पोरेट देखरेख. कर्मचाऱ्यांची प्रगती, थेट वेबिनार आणि ऑडिट नोंदी व्यवस्थापित करा.',
    'kpi.total_employees': 'एकूण कर्मचारी / प्रशिक्षणार्थी',
    'kpi.completion_rate': 'प्रशिक्षण पूर्णता दर',
    'kpi.assessment_rate': 'मूल्यांकन यश दर',
    'credits.title': 'कर्मचारी वापरकर्ता क्रेडिट्स',
    'credits.request_btn': 'क्रेडिट्सची विनंती करा (सुपर अ‍ॅडमिन आणि पार्टनर)',
    'credits.sample_csv': 'नमुना CSV टेम्पलेट',
    'credits.upload_tab': 'CSV रोस्टर अपलोड करा',
    'credits.add_emp_tab': 'कर्मचारी जोडण्याची विनंती',
    'credits.history_tab': 'विनंती इतिहास',
    'webinars.title': 'थेट जनजागृती वेबिनार आणि स्वयंचलित स्मरणपत्रे',
    'webinars.live_box': 'थेट वेबिनार',
    'webinars.reminders_box': 'प्रशिक्षण पूर्ण करण्यासाठी स्मरणपत्रे',
    'webinars.mail_to_list': 'सर्व कर्मचाऱ्यांना मेल करा',
    'webinars.send_now': 'आता पाठवा',
  },
};

interface I18nContextValue {
  lang: Language;
  setLang: (l: Language) => void;
  t: (key: string, fallback?: string) => string;
}

const I18nContext = createContext<I18nContextValue>({
  lang: 'en',
  setLang: () => {},
  t: (k, f) => f || k,
});

export const LanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lang, setLangState] = useState<Language>('en');

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const saved = window.localStorage.getItem('hryaar_client_lang');
      if (saved === 'en' || saved === 'mr') {
        setLangState(saved);
      }
    }
  }, []);

  const setLang = (l: Language) => {
    setLangState(l);
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('hryaar_client_lang', l);
    }
  };

  const t = (key: string, fallback?: string) => {
    return translations[lang]?.[key] || translations.en[key] || fallback || key;
  };

  return (
    <I18nContext.Provider value={{ lang, setLang, t }}>
      {children}
    </I18nContext.Provider>
  );
};

export const useLanguage = () => useContext(I18nContext);
