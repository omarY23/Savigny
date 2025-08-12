import React, { useState, useEffect } from 'react';
import './LandingPage.css'; // Assuming your CSS is in this file
// Import your actual assets
import LincolnLogo from './../../assets/lincoln_logo/3.png';
// import VectorArt from '../../assets/landing-page/vector2.png';
import Quote from './../../assets/landing-page/quote.png';
import DraftIcon from './../../assets/landing-page/draft.png'
import ReviewIcon from '../../assets/landing-page/review.png'
import MailIcon from './../../assets/landing-page/mail.png'
import DocIcon from './../../assets/landing-page/text.png'
import DashboardIcon from './../../assets/landing-page/dashboard.png'
import ResearchIcon from './../../assets/landing-page/search.png'

// New React Component for the animated word
const LegalWordAnimator = () => {
  const targetWord = "Legal";
  // State to hold the characters currently being displayed for animation
  const [displayChars, setDisplayChars] = useState(Array(targetWord.length).fill(''));
  // Characters to cycle through during the scramble effect
  const scrambleChars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";

  useEffect(() => {
    const timers = []; // To store all setTimeout/setInterval IDs for cleanup

    targetWord.split('').forEach((char, charIndex) => {
      // Stagger the start of each letter's animation
      timers.push(setTimeout(() => {
        let scrambleCount = 0;
        // Interval for rapidly cycling through scramble characters
        const scrambleInterval = setInterval(() => {
          if (scrambleCount < 15) { // Increased scramble iterations for a more noticeable effect
            setDisplayChars(prev => {
              const newChars = [...prev];
              // Pick a random character from scrambleChars
              newChars[charIndex] = scrambleChars[Math.floor(Math.random() * scrambleChars.length)];
              return newChars;
            });
            scrambleCount++;
          } else {
            // After scrambling, clear the interval and set the final correct character
            clearInterval(scrambleInterval);
            setDisplayChars(prev => {
              const newChars = [...prev];
              newChars[charIndex] = char; // Set to the target letter
              return newChars;
            });
          }
        }, 60); // Speed of character change during scramble (e.g., every 60ms for faster scramble)
        timers.push(scrambleInterval); // Store interval ID for cleanup
      }, charIndex * 200)); // Increased delay before each letter's scramble starts (e.g., 200ms apart)
    });

    // Cleanup function: Clear all timers and intervals if the component unmounts
    return () => {
      timers.forEach(timerId => {
        // Clear both setTimeout and setInterval to be safe
        clearTimeout(timerId);
        clearInterval(timerId);
      });
    };
  }, []); // Empty dependency array ensures this effect runs only once on mount

  return (
    <span className="animated-legal-word-container"> {/* Container for the whole word */}
        {displayChars.map((char, index) => (
            // Each character is rendered in a span for individual styling and animation
            <span key={index} className="animated-legal-char">
            {char}
            </span>
        ))}
        </span>
  );
};


export default function LandingPage() {
  const customerReviews = [
    {
      id: 1,
      avatar: 'https://placehold.co/60x60/FF5733/FFFFFF?text=K', // Placeholder image
      name: 'Karan',
      time: '1 week ago',
      rating: 5,
      review: 'My buying experience is so nice, and received me very politely. Riding experience is also very good. Very good performance. I never experienced such a kind of. Very good performance. I never experienced such a kind of. Very good performance. I never experienced such a kind of.',
    },
    {
      id: 2,
      avatar: 'https://placehold.co/60x60/3366FF/FFFFFF?text=C', // Placeholder image
      name: 'Catherine',
      time: '10 days ago',
      rating: 5,
      review: 'Had a great experience while buying, staff was friendly and helpful. The ride feels smooth and powerful. Truly impressed by the performance. Service quality is also commendable.Service quality is also commendable.Service quality is also commendable.',
    },
    {
      id: 3,
      avatar: 'https://placehold.co/60x60/33CC33/FFFFFF?text=P', // Placeholder image
      name: 'Peter',
      time: '2 weeks ago',
      rating: 4,
      review: 'The buying process was smooth and comfortable, staff behavior was excellent. Riding feels effortless and responsive. Performance exceeded my expectations. Service team was Performance exceeded my expectations. Service team was Performance exceeded my',
    },
    // {
    //   id: 4,
    //   avatar: 'https://placehold.co/60x60/9933FF/FFFFFF?text=A', // Placeholder image
    //   name: 'Alice',
    //   time: '3 days ago',
    //   rating: 5,
    //   review: 'From purchase to delivery, everything went perfectly. The staff treated me with respect. The ride is enjoyable and stable. Performance is outstanding. Service center is efficient and',
    // },
    // {
    //   id: 5,
    //   avatar: 'https://placehold.co/60x60/FF9900/FFFFFF?text=B', // Placeholder image
    //   name: 'Bob',
    //   time: '1 month ago',
    //   rating: 4,
    //   review: 'The buying process was smooth and comfortable, staff behavior was excellent. Riding feels effortless and responsive. Performance exceeded my expectations. Service team was',
    // },
  ];

  const renderStars = (rating) => {
    return Array.from({ length: 5 }, (_, i) => (
      <span key={i} className={`star ${i < rating ? 'filled' : ''}`}>
        ★
      </span>
    ));
  };

  // Removed renderLegalWord as it's now a separate component

  return (
    <div className="landing-wrapper">
      {/* Header */}
      <div className='gradient-bg'>
        {/* <div className="shining-gem-container">
          <svg viewBox="0 0 100 100" className="shining-gem-svg">
            <defs>
              <linearGradient id="diamondGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" style={{ stopColor: '#525252ff' }} />
                <stop offset="100%" style={{ stopColor: '#292929ff' }} />
              </linearGradient>
            </defs>
            <path 
              d="M50 5 Q65 35 95 50 Q65 65 50 95 Q35 65 5 50 Q35 35 50 5 Z" 
              fill="url(#diamondGradient)" 
            />
          </svg>
        </div> */}

        <div className='fx1'>
          <div className='fx2'>
            <header className="landing-header">
              <div className="brand">
                <img src={LincolnLogo} width='38%' height='38%' className='lincoln-logo' alt="Lincoln Logo" />
              </div>

              <nav className="nav-links">
                <a href="#about">About us</a>
                <a href="#services">Services</a>
                <a href="#pricing">Pricing</a>
                <a href="/login">Login</a>
              </nav>

              <button className="cta-btn">Contact Sales</button>
            </header>
          </div>
          <div className="hero-content">
            <h1>
              Navigating the <LegalWordAnimator /> landscape for
              <span> Success and Safety</span>
            </h1>

            <p className="hero-text">
              In essence, downstream tasks are the ultimate goals of a text-mining
              project, and transfer learning with pre-trained models is a highly
              efficient way to achieve them without having to train 
            </p>
            <div className='btn-wrapper'>
              <button className="cta-btn2">Request Lincoln Demo</button>
            </div>
          </div>
        </div>
        {/* Hero Image moved outside fx1 to allow it to float beside content */}
        <main className="landing-hero">
          {/* <div className="hero-image">
            <img
              src={VectorArt}
              alt="Lincoln hero"
              width='10rem' // This width should be controlled by CSS for responsiveness
            />
          </div> */}
        </main>
      </div> {/* End of gradient-bg */}

      <div className="black-content">
        <div className="black-content-inner">
          <div className='black-content-header'>
            - OUR MISSION -
            <p>streamline legal operations.</p> 
          </div>
          <div className="black-content-text">
            In essence, downstream tasks are the ultimate goals of a text-mining
            project, and transfer learning with pre-trained models is a highly
            efficient way to achieve them without having to train a new model
            from scratch for every single application.
          </div>

          <div className='content-nums'>
            <div className='content-number1'>
              300+
              <div className='content-numbers-text'>
                Minutes
              </div>
            </div>

            <div className='content-number2'>
              2500+
              <div className='content-numbers-text'>
                Possibilities
              </div>
            </div>
          </div>

          <div className='video-text'>
            Navigating the legal landscape for
          </div>
        </div>
        {/* Video Section */}
        <section className="video-section-container">
          <div className="video-content-wrapper">
            <div className="video-placeholder">
              {/* Replace with your actual video embed code */}
              <iframe
                width="100%"
                height="100%"
                src="https://www.youtube.com/embed/dQw4w9WgXcQ?si=fR_VwU6zI_lJ0j3N" // Example YouTube embed
                title="YouTube video player"
                frameBorder="0"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                referrerPolicy="strict-origin-when-cross-origin"
                allowFullScreen
              ></iframe>
            </div>
          </div>
        </section>

            <section className="our-services-section">
                        <div className="social-impact-header">
                        <h2>- OUR SERVICES -</h2>
                        <p>workflow optimization suite.</p>
                    </div>
                <div className='services-section'>
                    <div className='services-cards'>
                        <div className='services-card-row'>
                            <div className="services-card1">
                            <div className='icon-container'>
                                <img className='draft-icon-lgp' src={DraftIcon} height='40px' width='40px' />
                            </div>
                            <h2>Drafting Legal Documents </h2>
                            <p className="review-text">Lorem ipsum dolor sit amet consectetur adipisicing elit. Consectetur a inventore esse sequi eius aut voluptatum quam delectus, voluptates aliquam reprehend</p>
                            </div>
                            <div className="services-card2">
                                <div className='icon-container-black'>
                                <img className='review-icon-lgp' src={ReviewIcon} height='35px' width='35px' />
                                </div>
                            <h2>Review Legal Documents </h2>
                            <p className="review-text">Lorem ipsum dolor sit amet consectetur adipisicing elit. Consectetur a inventore esse sequi eius aut voluptatum quam delectus, voluptates aliquam reprehend</p>
                            </div>
                            <div className="services-card1">
                                <div className='icon-container'>
                                <img className='mail-icon-lgp' src={MailIcon} height='40px' width='40px' />
                                </div>
                            <h2>Intelligent Mailing Integration</h2>
                            <p className="review-text">Lorem ipsum dolor sit amet consectetur adipisicing elit. Consectetur a inventore esse sequi eius aut voluptatum quam delectus, voluptates aliquam reprehend</p>
                            </div>          
                        </div>

                        <div className='services-card-row'>
                            <div className="services-card2">
                                <div className='icon-container-black'>
                                    <img className='research-icon-lgp' src={ResearchIcon} height='45px' width='45px' />
                                </div>
                            <h2>Legal Research </h2>
                            <p className="review-text">Lorem ipsum dolor sit amet consectetur adipisicing elit. Consectetur a inventore esse sequi eius aut voluptatum quam delectus, voluptates aliquam reprehend</p>
                            </div>
                            <div className="services-card1">
                                 <div className='icon-container'>
                                <img className='doc-icon-lgp' src={DocIcon} height='40px' width='40px' />
                                </div>
                            <h2>AI Assisted Editor </h2>
                            <p className="review-text">Lorem ipsum dolor sit amet consectetur adipisicing elit. Consectetur a inventore esse sequi eius aut voluptatum quam delectus, voluptates aliquam reprehend</p>
                            </div>
                            <div className="services-card2">
                                <div className='icon-container-black'>
                                <img className='dashboard-icon-lgp' src={DashboardIcon} height='35px' width='35px' />
                            </div>
                            <h2>Case Management </h2>
                            <p className="review-text">Lorem ipsum dolor sit amet consectetur adipisicing elit. Consectetur a inventore esse sequi eius aut voluptatum quam delectus, voluptates aliquam reprehend</p>
                            </div>          
                        </div>
                    </div>
                </div>
            
        </section>


        <section className="social-impact-section">
          <div className="review-impact-header">
            <h2>- READ REVIEWS -</h2>
            <p>ride with confidence.</p>
          </div>
        </section>

        {/* What our customers are saying section */}


        <section className="customer-reviews-section">
          <div className="customer-reviews-header-wrapper">
            <div className='quotes'>
              <img src={Quote} alt="Large Quote Icon" className="large-quote-icon1" />
              <img src={Quote} alt="Large Quote Icon" className="large-quote-icon2" />
            </div>

            <div className="customer-reviews-title-and-nav">
              <h2>What our customers are saying</h2>
              <div className="customer-reviews-navigation">
                <span className="arrow-button">&larr;</span>
                <div className="pagination-dots">
                  {/* Add dynamic dots based on number of cards/pages */}
                  <span className="dot active"></span>
                  <span className="dot"></span>
                  <span className="dot"></span>
                </div>
                <span className="arrow-button">&rarr;</span>
              </div>
            </div>
          </div>

          <div className="customer-reviews-cards">
            {customerReviews.map((review) => (
              <div key={review.id}> {/* Added key to the outer div */}
                <div className="customer-review-card">
                  <p className="review-text">{review.review}</p>
                  <div className="star-rating">
                    {renderStars(review.rating)}
                  </div>
                </div>
                <div className="review-meta">
                  <img src={review.avatar} alt={review.name} className="reviewer-avatar" />
                  <div className="reviewer-info">
                    <span className="reviewer-name">{review.name}</span>
                    <span className="review-time">{review.time}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className='conclusion-section'>
            <div className='conclusion-card'>
            <h2>Lets make things happen!</h2>
            <p>Lorem ipsum dolor sit amet consectetur adipisicing elit. Dolor beatae tenetur praesentium non dolorem, et nostrum? Fugit error accusamus porro delectus consequuntur provident sunt omnis! Illum, impedit! Reprehenderit, autem mollitia!</p>
            </div>
        </section>

         <footer className="footer-section">
        <div className="footer-content-wrapper">
          {/* Column 1 */}
          <div className="footer-column">
            <h3 className="footer-heading">Subscribe to our newsletter</h3>

            <p className="footer-text">
              In essence, downstream tasks are the ultimate goals of a text mining project, and transfer learning with pre-trained models.
            </p>
            <a href="#learn-more" className="footer-link">Learn More</a>
          </div>

          {/* Column 2 */}
          <div className="footer-column">
            <h3 className="footer-heading">Subscribe to our newsletter</h3>
            <div className='input-newsletter'>
                <input type="email" placeholder="Your email" className="newsletter-input" />
                <button className="newsletter-btn">Subscribe</button>
                </div>
            <p className="footer-text footer-text-small">
              In essence, downstream tasks are the ultimate goals of a text mining projected models
            </p>
          </div>

          {/* Column 3 */}
          <div className="footer-column">
            <h3 className="footer-heading">Contact Info</h3>
            <p className="footer-contact-item">mail</p>
            <p className="footer-contact-item">mobile number</p>
            <p className="footer-contact-item">linkedin</p>
          </div>
        </div>
      </footer>

      </div> {/* End of black-content */}
    </div>
  );
}