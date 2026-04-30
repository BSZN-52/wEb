console.log('Script.js загружен');

// ============================================
// ЖИВОЙ ПОИСК
// ============================================

const searchInput = document.getElementById('searchInput');
const searchResults = document.getElementById('searchResults');
let searchTimeout;

if (searchInput) {
    searchInput.addEventListener('input', function () {
        const query = this.value.trim();

        clearTimeout(searchTimeout);

        if (query.length < 2) {
            searchResults.style.display = 'none';
            searchResults.innerHTML = '';
            return;
        }

        searchTimeout = setTimeout(function () {
            fetch(`/api/search?q=${encodeURIComponent(query)}`)
                .then(response => response.json())
                .then(data => {
                    if (data.length > 0) {
                        let html = '';
                        data.forEach(movie => {
                            html += `
                                <a href="/movie/${movie.id}" class="search-result-item">
                                    <div class="result-title">${movie.title}</div>
                                    <div class="result-meta">
                                        ${movie.year} • ${movie.genre} • ⭐ ${movie.rating}
                                        ${movie.user_rating ? ` • 👥 ${movie.user_rating}` : ''}
                                    </div>
                                </a>
                            `;
                        });
                        searchResults.innerHTML = html;
                        searchResults.style.display = 'block';
                    } else {
                        searchResults.innerHTML = '<div class="no-results-dropdown">Ничего не найдено</div>';
                        searchResults.style.display = 'block';
                    }
                })
                .catch(error => {
                    console.error('Ошибка поиска:', error);
                    searchResults.style.display = 'none';
                });
        }, 300);
    });

    // Закрытие при клике вне области поиска
    document.addEventListener('click', function (e) {
        if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
            searchResults.style.display = 'none';
        }
    });
}

// ============================================
// ТРЕЙЛЕРЫ
// ============================================

function openTrailer(url) {
    console.log('=== ОТКРЫТИЕ ТРЕЙЛЕРА ===');
    console.log('Исходный URL:', url);

    const modal = document.getElementById('trailerModal');
    const iframe = document.getElementById('trailerFrame');

    if (!modal || !iframe) {
        console.error('Модальное окно или iframe не найдены!');
        alert('ОШИБКА: Элементы трейлера не найдены на странице');
        return;
    }

    if (!url || url === 'None' || url === '' || url === 'null') {
        alert('У этого фильма нет трейлера');
        return;
    }

    try {
        // Очищаем iframe
        iframe.src = '';

        setTimeout(function () {
            let videoUrl = url;

            // Проверяем и корректируем URL
            if (videoUrl.includes('youtube.com/watch?v=')) {
                // Конвертируем обычную ссылку в embed
                const videoId = videoUrl.split('v=')[1].split('&')[0];
                videoUrl = `https://www.youtube.com/embed/${videoId}`;
            }

            if (!videoUrl.includes('youtube.com/embed/')) {
                console.error('Неверный формат URL:', videoUrl);
                alert('Неверная ссылка на трейлер');
                return;
            }

            // Добавляем параметры автозапуска
            if (videoUrl.includes('?')) {
                videoUrl += '&autoplay=1&rel=0&modestbranding=1';
            } else {
                videoUrl += '?autoplay=1&rel=0&modestbranding=1';
            }

            console.log('Финальный URL:', videoUrl);

            // Устанавливаем URL и показываем модалку
            iframe.src = videoUrl;
            modal.style.display = 'flex';
            document.body.style.overflow = 'hidden';

            console.log('✅ Трейлер открыт');

            // Проверка загрузки
            setTimeout(function () {
                if (!iframe.src || iframe.src === '') {
                    console.error('❌ iframe.src пустой!');
                    alert('Не удалось загрузить трейлер');
                    closeTrailer();
                } else {
                    console.log('✅ iframe.src установлен:', iframe.src);
                }
            }, 2000);

        }, 100);

    } catch (error) {
        console.error('❌ ОШИБКА при открытии трейлера:', error);
        alert('Произошла ошибка: ' + error.message);
    }
}

function closeTrailer() {
    console.log('Закрытие трейлера');

    const modal = document.getElementById('trailerModal');
    const iframe = document.getElementById('trailerFrame');

    if (iframe) {
        iframe.src = '';
    }

    if (modal) {
        modal.style.display = 'none';
    }

    document.body.style.overflow = 'auto';
}

// Закрытие по ESC
document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
        const modal = document.getElementById('trailerModal');
        if (modal && modal.style.display === 'flex') {
            closeTrailer();
        }
    }
});

// ============================================
// ПРОВЕРКА ПРИ ЗАГРУЗКЕ
// ============================================

window.addEventListener('load', function () {
    console.log('=== ПРОВЕРКА ЭЛЕМЕНТОВ СТРАНИЦЫ ===');

    const modal = document.getElementById('trailerModal');
    const iframe = document.getElementById('trailerFrame');
    const trailerButtons = document.querySelectorAll('.btn-trailer');

    console.log('Модальное окно:', modal ? '✅ Найдено' : '❌ НЕ найдено');
    console.log('iframe:', iframe ? '✅ Найден' : '❌ НЕ найден');
    console.log('Кнопок трейлеров:', trailerButtons.length);

    if (trailerButtons.length > 0) {
        console.log('Первая кнопка:', trailerButtons[0]);
        console.log('onclick:', trailerButtons[0].getAttribute('onclick'));
    }
});

// ============================================
// ДОПОЛНИТЕЛЬНЫЕ ФУНКЦИИ
// ============================================

// Разворот длинных комментариев (для страницы фильма)
function toggleComment(btn) {
    const commentContent = btn.parentElement;
    const commentText = commentContent.querySelector('.comment-text');
    const fullText = commentContent.dataset.full;

    if (btn.textContent === 'Показать полностью') {
        commentText.textContent = fullText;
        btn.textContent = 'Свернуть';
    } else {
        commentText.textContent = fullText.substring(0, 300) + '...';
        btn.textContent = 'Показать полностью';
    }
}

// Счетчик символов (для формы комментария)
const textarea = document.getElementById('content');
const charCount = document.getElementById('charCount');

if (textarea && charCount) {
    textarea.addEventListener('input', function () {
        charCount.textContent = this.value.length;

        if (this.value.length >= 1000) {
            charCount.style.color = '#dc3545';
        } else if (this.value.length >= 900) {
            charCount.style.color = '#ffc107';
        } else {
            charCount.style.color = 'inherit';
        }
    });
}

console.log('✅ Все функции загружены');