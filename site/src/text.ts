// Every sentence the pages build themselves, in both languages. Fixed text is in the HTML files.

import type { Verdict } from "./data";
import type { Freshness } from "./state";

export type Lang = "en" | "el";

const LOCALE = { en: "en-GB", el: "el-GR" } as const;

export interface Text {
  number(value: number): string;
  percent(value: number, digits?: number): string;
  date(day: string): string;
  moment(iso: string): string;
  series: Record<"ours" | "official" | "actual" | "last_week", string>;
  andRange: string;
  strip: string;
  greenest: string;
  hour: string;
  likely(low: string, high: string): string;
  share(value: string): string;
  range(from: string, to: string): string;
  headline(when: "tomorrow" | "today", mw: string, hour: string): string;
  againstWeek(percent: number): string;
  intro(date: string): string;
  official(mw: string, hour: string): string;
  noOfficial: string;
  officialEarly: string;
  saved(moment: string, onTime: boolean): string;
  fallback: string;
  notice: Record<Freshness, string>;
  oldTitle(date: string): string;
  chartLabel(low: string, lowHour: string, high: string, highHour: string): string;
  scale(from: string): string;
  greenTitle(from: string, to: string): string;
  greenBody(day: string, best: string, over: boolean): string;
  greenLater: string;
  best(length: number, from: string, to: string, share: string): string;
  worst(from: string, to: string, share: string): string;
  noWindow: string;
  degrees(value: number): string;
  why: {
    title: Record<"tomorrow" | "today", string>;
    rows: [string, string, string, string];
    normal: string;
    range(low: string, high: string): string;
    warmer(degrees: string, colder: boolean): string;
    sameTemperature: string;
    effect: Record<"up" | "down" | "little", string>;
    holiday: Record<"now" | "then" | "both", string>;
    change(percent: number): string;
  };
  board: {
    head: [string, string, string];
    rows: Record<"ours" | "official" | "last_week", string>;
    none: string;
    early(days: number): string;
    verdict: Record<Exclude<Verdict, "too early">, [string, string]>;
    counts(c: { scored: number; missed: number; late: number; fallback: number; no_official: number }): string;
    recent: string;
    all: string;
  };
  past: {
    none: string;
    missed: [string, string];
    unknown: string;
    waiting: string;
    errors(ours: string, official: string | null, week: string, early: boolean): string;
    late: string;
  };
  method: {
    models: Record<"blend" | "ridge" | "lightgbm", string>;
    chartLabel(model: string, error: string): string;
    error(day: string, year: string): string;
    working: string;
    off: string;
  };
  error: string;
  months: string[];
}

const NB = "\u00a0";

const formats = (lang: Lang) => {
  const zone = { timeZone: "Europe/Athens" } as const;
  const whole = new Intl.NumberFormat(LOCALE[lang], { maximumFractionDigits: 0, useGrouping: "always" });
  const date = new Intl.DateTimeFormat(LOCALE[lang], {
    timeZone: "UTC", weekday: "long", day: "numeric", month: "long", year: "numeric",
  });
  const day = new Intl.DateTimeFormat(LOCALE[lang], { ...zone, day: "numeric", month: "long" });
  const time = new Intl.DateTimeFormat("en-GB", { ...zone, hour: "2-digit", minute: "2-digit" });
  const degree = new Intl.NumberFormat(LOCALE[lang], { maximumFractionDigits: 1 });
  const month = new Intl.DateTimeFormat(LOCALE[lang], { timeZone: "UTC", month: "short" });
  return {
    number: (v: number) => whole.format(v),
    percent: (v: number, digits = 0) =>
      `${new Intl.NumberFormat(LOCALE[lang], { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v)}%`,
    degrees: (v: number) => `${degree.format(v)}${NB}°C`,
    date: (d: string) => date.format(new Date(`${d}T12:00:00Z`)),
    clock: (iso: string) => [day.format(new Date(iso)), time.format(new Date(iso))] as const,
    months: Array.from({ length: 12 }, (_, i) => month.format(new Date(Date.UTC(2025, i, 15)))),
  };
};

const en = formats("en");
const el = formats("el");
const NEAR = 1; // percent: closer than this reads as "about the same"

export const TEXT: Record<Lang, Text> = {
  en: {
    ...en,
    moment: (iso) => en.clock(iso).join(" at "),
    series: {
      ours: "Our forecast", official: "Official forecast",
      actual: "Actual demand", last_week: "Same as last week",
    },
    andRange: " and likely range",
    strip: "Wind and solar, 0 to 100% of demand",
    greenest: "Greenest hours",
    hour: "Hour",
    likely: (low, high) => `Likely ${low} to ${high} MW`,
    share: (v) => `Wind and solar: ${v} of demand`,
    range: (from, to) => `${from} to ${to}`,
    headline: (when, mw, hour) =>
      `${when === "tomorrow" ? "Tomorrow" : "Today"}, demand should peak at ${mw}${NB}MW around${NB}${hour}`,
    againstWeek: (p) =>
      Math.abs(p) <= NEAR
        ? "That is about the same as the average daily peak of the past week."
        : `That is about ${Math.abs(p)}% ${p > 0 ? "higher" : "lower"} than the average daily peak of the past week.`,
    intro: (date) =>
      `This is how much electricity we expect Greece to use in each hour of ${date}. One megawatt (MW) is enough to run about 500 electric kettles at the same time.`,
    official: (mw, hour) =>
      `The official forecast, published by the grid operator, expects a peak of ${mw}${NB}MW around ${hour}.`,
    noOfficial: "The official forecast is added in the afternoon.",
    officialEarly:
      "This copy of the official forecast was saved too early, before its final version. Comparing with it would not be fair, so this day is left out of the average scores.",
    saved: (moment, onTime) =>
      onTime
        ? `Our forecast was saved on ${moment}, before the 11:00 deadline. It cannot be changed any more.`
        : `Our forecast was saved on ${moment}, after the 11:00 deadline. It is shown, but does not count in the scores.`,
    fallback:
      "This morning’s demand was not available, so this forecast comes from a simpler backup model.",
    notice: {
      none: "The first forecast, for 1 January 2027, will be made on the morning of 31 December 2026.",
      tomorrow: "",
      today: "Tomorrow’s forecast is made this morning, usually by 11:00 Athens time. Until then, this is today’s.",
      overdue: "Tomorrow’s forecast has not arrived. This is today’s forecast.",
      old: "Something is wrong: there is no current forecast. The newest one is for a day that is over.",
    },
    oldTitle: (date) => `The newest forecast was for ${date}`,
    chartLabel: (low, lowHour, high, highHour) =>
      `Demand by hour. Lowest: ${low} MW at ${lowHour}. Highest: ${high} MW at ${highHour}. Use the left and right arrow keys to read each hour.`,
    scale: (from) => `The vertical scale starts at ${from} MW, not zero, to make the differences visible.`,
    greenTitle: (from, to) => `Greenest hours: ${from} to ${to}`,
    greenBody: (day, best, over) =>
      `Over the whole day, wind and solar are expected to equal about ${day} of demand. Between these hours they reach about ${best}, so this is when using electricity is likely to be greenest.` +
      (over
        ? " More than 100% means they could produce more than Greece is using at that moment. The extra can be exported, stored or switched off."
        : ""),
    greenLater: "Available this evening, once the official wind and solar forecast is published.",
    best: (length, from, to, share) =>
      `Best ${length === 1 ? "hour" : `${length} hours`}: ${from} to ${to}, when wind and solar should reach about ${share} of demand.`,
    worst: (from, to, share) => `The least green choice is ${from} to ${to}, with about ${share}.`,
    noWindow: "There is not enough of today left for this. Tomorrow’s hours appear in the evening.",
    why: {
      title: { tomorrow: "Why tomorrow looks like this", today: "Why today looks like this" },
      rows: ["Average temperature", "Lowest and highest", "Holiday", "Average demand"],
      normal: "No",
      range: (low, high) => `${low} to ${high}`,
      warmer: (d, colder) => `It should be ${d} ${colder ? "colder" : "warmer"} than a week earlier`,
      sameTemperature: "The temperature should be about the same as a week earlier",
      effect: {
        up: ", which usually means more heating or cooling and pushes demand up.",
        down: ", which usually means less heating or cooling and pulls demand down.",
        little: ", which should change heating and cooling very little.",
      },
      holiday: {
        now: "It is a public holiday, and demand is usually lower when offices and factories close.",
        then: "A week earlier was a public holiday, when demand is usually lower, so a rise is normal.",
        both: "Both days are public holidays, when demand is usually lower.",
      },
      change: (p) =>
        Math.abs(p) <= NEAR
          ? "Overall, we expect about the same demand as a week earlier."
          : `Overall, we expect ${Math.abs(p)}% ${p > 0 ? "more" : "less"} demand than a week earlier.`,
    },
    board: {
      head: ["", "Average error, MW", "Of demand"],
      rows: { ours: "Our model", official: "Official forecast", last_week: "Same as last week" },
      none: "There are no average scores yet. Each day is scored two days later, once real demand is known. 1 January 2027 is left out, because we saved the official forecast for it too early. The first day that counts is 2 January, and its score is expected on 4 January.",
      early: (days) =>
        `Too early to tell. ${days} ${days === 1 ? "day has" : "days have"} been scored so far. We wait for 30 before saying who is better, because a few lucky days prove nothing.`,
      verdict: {
        close: ["Too close to call.", "The gap between us and the official forecast is small enough to be luck."],
        ours: ["Our model is ahead.", "The gap is larger than luck would easily explain."],
        official: ["The official forecast is ahead.", "The gap is larger than luck would easily explain."],
      },
      counts: (c) =>
        `Since the start: ${c.scored} days scored, ${c.missed} missed, ${c.late} late, ${c.fallback} made with the backup model. Only forecasts saved on time count in the table.${c.no_official ? ` Days left out because the official forecast was missing or saved too early: ${c.no_official}.` : ""}`,
      recent: "Last 30 days",
      all: "All days",
    },
    past: {
      none: "Nothing to look back at yet. The first forecast day is 1 January 2027.",
      missed: ["No forecast was saved for this day", "Missed days stay missed. We never fill them in afterwards, because then it would not be a forecast."],
      unknown: "There is no information for this day yet.",
      waiting: "This day has not been scored yet. Actual demand is added two days later.",
      errors: (ours, official, week, early) =>
        `Average error that day: ours ${ours} MW, ${official ? `official ${official} MW` : early ? "official not compared" : "official not saved"}, same as last week ${week} MW.`,
      late: "This forecast was saved late, so it does not count in the scores.",
    },
    method: {
      models: { blend: "Average of the two", ridge: "Ridge regression", lightgbm: "LightGBM" },
      chartLabel: (model, error) =>
        `${model} and actual demand on one day of 2025. Average error ${error} MW. Use the left and right arrow keys to read each hour.`,
      error: (day, year) => `Average error on this day: ${day} MW. Over all of 2025: ${year} MW.`,
      working: "Working day",
      off: "Weekend or holiday",
    },
    error: "The forecast data could not be read, so nothing is shown. Please try again later.",
  },
  el: {
    ...el,
    moment: (iso) => el.clock(iso).join(" στις "),
    series: {
      ours: "Η πρόβλεψή μας", official: "Επίσημη πρόβλεψη",
      actual: "Πραγματική ζήτηση", last_week: "Ίδια με την περασμένη εβδομάδα",
    },
    andRange: " και πιθανό εύρος",
    strip: "Άνεμος και ήλιος, 0 έως 100% της ζήτησης",
    greenest: "Οι πιο πράσινες ώρες",
    hour: "Ώρα",
    likely: (low, high) => `Πιθανό εύρος ${low} έως ${high} MW`,
    share: (v) => `Άνεμος και ήλιος: ${v} της ζήτησης`,
    range: (from, to) => `${from} έως ${to}`,
    headline: (when, mw, hour) =>
      `${when === "tomorrow" ? "Αύριο" : "Σήμερα"} η ζήτηση αναμένεται να φτάσει έως τα ${mw}${NB}MW, γύρω${NB}στις${NB}${hour}`,
    againstWeek: (p) =>
      Math.abs(p) <= NEAR
        ? "Είναι περίπου ίση με τη μέση ημερήσια αιχμή της τελευταίας εβδομάδας."
        : `Είναι περίπου ${Math.abs(p)}% ${p > 0 ? "υψηλότερη" : "χαμηλότερη"} από τη μέση ημερήσια αιχμή της τελευταίας εβδομάδας.`,
    intro: (date) =>
      `Τόσο ρεύμα περιμένουμε να καταναλώσει η Ελλάδα κάθε ώρα της ημέρας: ${date}. Ένα μεγαβάτ (MW) αρκεί για να λειτουργούν ταυτόχρονα περίπου 500 βραστήρες νερού.`,
    official: (mw, hour) =>
      `Η επίσημη πρόβλεψη, που δημοσιεύει ο διαχειριστής του συστήματος, περιμένει αιχμή ${mw}${NB}MW γύρω στις ${hour}.`,
    noOfficial: "Η επίσημη πρόβλεψη προστίθεται το απόγευμα.",
    officialEarly:
      "Αυτό το αντίγραφο της επίσημης πρόβλεψης αποθηκεύτηκε πολύ νωρίς, πριν από την τελική της έκδοση. Η σύγκριση δεν θα ήταν δίκαιη, οπότε η ημέρα δεν μετράει στους μέσους όρους.",
    saved: (moment, onTime) =>
      onTime
        ? `Η πρόβλεψή μας αποθηκεύτηκε στις ${moment}, πριν από την προθεσμία των 11:00. Δεν μπορεί πλέον να αλλάξει.`
        : `Η πρόβλεψή μας αποθηκεύτηκε στις ${moment}, μετά την προθεσμία των 11:00. Εμφανίζεται, αλλά δεν μετράει στη βαθμολογία.`,
    fallback:
      "Η σημερινή πρωινή ζήτηση δεν ήταν διαθέσιμη, οπότε η πρόβλεψη προέρχεται από ένα απλούστερο εφεδρικό μοντέλο.",
    notice: {
      none: "Η πρώτη πρόβλεψη, για την 1η Ιανουαρίου 2027, θα γίνει το πρωί της 31ης Δεκεμβρίου 2026.",
      tomorrow: "",
      today: "Η αυριανή πρόβλεψη γίνεται σήμερα το πρωί, συνήθως έως τις 11:00. Μέχρι τότε βλέπετε τη σημερινή.",
      overdue: "Η αυριανή πρόβλεψη δεν έχει φτάσει. Βλέπετε τη σημερινή.",
      old: "Κάτι δεν πάει καλά: δεν υπάρχει τρέχουσα πρόβλεψη. Η πιο πρόσφατη αφορά ημέρα που έχει περάσει.",
    },
    oldTitle: (date) => `Η πιο πρόσφατη πρόβλεψη ήταν για: ${date}`,
    chartLabel: (low, lowHour, high, highHour) =>
      `Ζήτηση ανά ώρα. Χαμηλότερη: ${low} MW στις ${lowHour}. Υψηλότερη: ${high} MW στις ${highHour}. Με το αριστερό και το δεξί βέλος διαβάζετε κάθε ώρα.`,
    scale: (from) => `Η κάθετη κλίμακα ξεκινά από τα ${from} MW και όχι από το μηδέν, για να φαίνονται οι διαφορές.`,
    greenTitle: (from, to) => `Οι πιο πράσινες ώρες: ${from} έως ${to}`,
    greenBody: (day, best, over) =>
      `Σε όλη την ημέρα, ο άνεμος και ο ήλιος αναμένεται να καλύψουν ποσότητα ίση με περίπου το ${day} της ζήτησης. Σε αυτές τις ώρες φτάνουν περίπου το ${best}, οπότε τότε η χρήση ρεύματος είναι πιθανότατα πιο πράσινη.` +
      (over
        ? " Πάνω από 100% σημαίνει ότι θα μπορούσαν να παράγουν περισσότερο από όσο καταναλώνει η Ελλάδα εκείνη τη στιγμή. Το πλεόνασμα μπορεί να εξαχθεί, να αποθηκευτεί ή να περικοπεί."
        : ""),
    greenLater: "Διαθέσιμο το βράδυ, όταν δημοσιευτεί η επίσημη πρόβλεψη για άνεμο και ήλιο.",
    best: (length, from, to, share) =>
      `${length === 1 ? "Καλύτερη ώρα" : `Καλύτερες ${length} ώρες`}: ${from} έως ${to}, όταν ο άνεμος και ο ήλιος αναμένεται να φτάσουν περίπου το ${share} της ζήτησης.`,
    worst: (from, to, share) => `Η λιγότερο πράσινη επιλογή είναι ${from} έως ${to}, με περίπου ${share}.`,
    noWindow: "Δεν απομένουν αρκετές ώρες σήμερα. Οι αυριανές ώρες εμφανίζονται το βράδυ.",
    why: {
      title: { tomorrow: "Γιατί η αυριανή ημέρα είναι έτσι", today: "Γιατί η σημερινή ημέρα είναι έτσι" },
      rows: ["Μέση θερμοκρασία", "Ελάχιστη και μέγιστη", "Αργία", "Μέση ζήτηση"],
      normal: "Όχι",
      range: (low, high) => `${low} έως ${high}`,
      warmer: (d, colder) => `Αναμένεται ${d} ${colder ? "πιο κρύα" : "πιο ζεστή"} ημέρα από ό,τι μία εβδομάδα πριν`,
      sameTemperature: "Η θερμοκρασία αναμένεται περίπου ίδια με μία εβδομάδα πριν",
      effect: {
        up: ". Αυτό συνήθως σημαίνει περισσότερη θέρμανση ή ψύξη και ανεβάζει τη ζήτηση.",
        down: ". Αυτό συνήθως σημαίνει λιγότερη θέρμανση ή ψύξη και κατεβάζει τη ζήτηση.",
        little: ". Αυτό αλλάζει ελάχιστα τη θέρμανση και την ψύξη.",
      },
      holiday: {
        now: "Είναι αργία, και η ζήτηση είναι συνήθως χαμηλότερη όταν κλείνουν γραφεία και εργοστάσια.",
        then: "Μία εβδομάδα πριν ήταν αργία, όταν η ζήτηση είναι συνήθως χαμηλότερη, οπότε μια άνοδος είναι φυσιολογική.",
        both: "Και οι δύο ημέρες είναι αργίες, όταν η ζήτηση είναι συνήθως χαμηλότερη.",
      },
      change: (p) =>
        Math.abs(p) <= NEAR
          ? "Συνολικά περιμένουμε περίπου την ίδια ζήτηση με μία εβδομάδα πριν."
          : `Συνολικά περιμένουμε ${Math.abs(p)}% ${p > 0 ? "μεγαλύτερη" : "μικρότερη"} ζήτηση από ό,τι μία εβδομάδα πριν.`,
    },
    board: {
      head: ["", "Μέσο σφάλμα, MW", "Της ζήτησης"],
      rows: { ours: "Το μοντέλο μας", official: "Επίσημη πρόβλεψη", last_week: "Ίδια με την περασμένη εβδομάδα" },
      none: "Δεν υπάρχουν ακόμη μέσοι όροι. Κάθε ημέρα βαθμολογείται δύο ημέρες αργότερα, όταν είναι γνωστή η πραγματική ζήτηση. Η 1η Ιανουαρίου 2027 δεν μετράει, γιατί αποθηκεύσαμε πολύ νωρίς την επίσημη πρόβλεψη για εκείνη την ημέρα. Η πρώτη ημέρα που μετράει είναι η 2α Ιανουαρίου και η βαθμολογία της αναμένεται στις 4 Ιανουαρίου.",
      early: (days) =>
        `Είναι νωρίς για συμπεράσματα. ${days === 1 ? "Έχει βαθμολογηθεί 1 ημέρα" : `Έχουν βαθμολογηθεί ${days} ημέρες`} έως τώρα. Περιμένουμε τις 30 πριν πούμε ποιος είναι καλύτερος, γιατί λίγες τυχερές ημέρες δεν αποδεικνύουν τίποτα.`,
      verdict: {
        close: ["Πολύ κοντά για να κριθεί.", "Η διαφορά μας από την επίσημη πρόβλεψη είναι τόσο μικρή που μπορεί να οφείλεται στην τύχη."],
        ours: ["Το μοντέλο μας προηγείται.", "Η διαφορά είναι μεγαλύτερη από όση θα εξηγούσε εύκολα η τύχη."],
        official: ["Η επίσημη πρόβλεψη προηγείται.", "Η διαφορά είναι μεγαλύτερη από όση θα εξηγούσε εύκολα η τύχη."],
      },
      counts: (c) =>
        `Από την αρχή: βαθμολογημένες ημέρες ${c.scored}, χαμένες ${c.missed}, εκπρόθεσμες ${c.late}, με εφεδρικό μοντέλο ${c.fallback}. Στον πίνακα μετρούν μόνο όσες προβλέψεις αποθηκεύτηκαν εγκαίρως.${c.no_official ? ` Ημέρες που δεν μετρούν επειδή η επίσημη πρόβλεψη έλειπε ή αποθηκεύτηκε πολύ νωρίς: ${c.no_official}.` : ""}`,
      recent: "Τελευταίες 30 ημέρες",
      all: "Όλες οι ημέρες",
    },
    past: {
      none: "Δεν υπάρχουν ακόμη προηγούμενες ημέρες. Η πρώτη ημέρα πρόβλεψης είναι η 1η Ιανουαρίου 2027.",
      missed: ["Δεν αποθηκεύτηκε πρόβλεψη για αυτή την ημέρα", "Οι χαμένες ημέρες μένουν χαμένες. Δεν τις συμπληρώνουμε ποτέ εκ των υστέρων, γιατί τότε δεν θα ήταν πρόβλεψη."],
      unknown: "Δεν υπάρχουν ακόμη στοιχεία για αυτή την ημέρα.",
      waiting: "Αυτή η ημέρα δεν έχει βαθμολογηθεί ακόμη. Η πραγματική ζήτηση προστίθεται δύο ημέρες αργότερα.",
      errors: (ours, official, week, early) =>
        `Μέσο σφάλμα εκείνης της ημέρας: εμείς ${ours} MW, ${official ? `επίσημη ${official} MW` : early ? "η επίσημη δεν συγκρίθηκε" : "η επίσημη δεν αποθηκεύτηκε"}, ίδια με την περασμένη εβδομάδα ${week} MW.`,
      late: "Αυτή η πρόβλεψη αποθηκεύτηκε εκπρόθεσμα, οπότε δεν μετράει στη βαθμολογία.",
    },
    method: {
      models: { blend: "Μέσος όρος των δύο", ridge: "Παλινδρόμηση ridge", lightgbm: "LightGBM" },
      chartLabel: (model, error) =>
        `${model} και πραγματική ζήτηση σε μία ημέρα του 2025. Μέσο σφάλμα ${error} MW. Με το αριστερό και το δεξί βέλος διαβάζετε κάθε ώρα.`,
      error: (day, year) => `Μέσο σφάλμα αυτή την ημέρα: ${day} MW. Σε όλο το 2025: ${year} MW.`,
      working: "Εργάσιμη ημέρα",
      off: "Σαββατοκύριακο ή αργία",
    },
    error: "Δεν ήταν δυνατή η ανάγνωση των δεδομένων, οπότε δεν εμφανίζεται τίποτα. Δοκιμάστε ξανά αργότερα.",
  },
};
